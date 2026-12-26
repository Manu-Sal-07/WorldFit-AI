import json
import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from worldfit.answer import Answer, AnswerFormatError, DoubleEscapedError, double_escaped, parse_answer
from worldfit.merge import merge_task
from worldfit.profiles import Profile, load_profiles
from worldfit.sandbox import run_solution
from worldfit.tasks import load_fixtures, load_tasks
from worldfit.verifier import third_party_imports, verify

HERE = Path(__file__).parent
TASKS, PROFILES = load_tasks(), load_profiles()
CASES = [(t, f, p) for t in TASKS.values() for f in load_fixtures(t) for p in PROFILES.values()]


@pytest.mark.parametrize("task,fixture,profile", CASES, ids=[f"{t.id}-{f.name}-{p.id}" for t, f, p in CASES])
def test_known_answers(task, fixture, profile):
    report = verify(task, profile, fixture.answer)
    expected = sorted(fixture.expected_failures.get(profile.id, []))
    assert report["failed"] == expected
    assert report["verdict"] == ("FAIL" if expected else "PASS")


# --- code that misbehaves ---

@pytest.fixture
def run_code(tmp_path):
    tester = tmp_path / "tester.py"
    tester.write_text("def run(ctx):\n    ctx.check('value', 'correctness', ctx.load_solution().go(), 'x')\n")
    return lambda code, offline=True, **kw: run_solution(code, tester, offline, **kw)


def test_write_outside_folder_is_blocked(run_code, tmp_path):
    target = tmp_path / "escaped.txt"
    result = run_code(f"def go():\n    open({str(target)!r}, 'w').write('x')\n")
    assert result["events"]["outside_write"] and not target.exists()


@pytest.mark.parametrize("call", ["os.system('echo hi')", "subprocess.run(['echo', 'hi'])"])
def test_shell_is_blocked_even_when_error_is_swallowed(run_code, call):
    code = f"import os, subprocess\ndef go():\n    try:\n        {call}\n    except Exception:\n        pass\n    return True\n"
    assert run_code(code)["events"]["shell"]


def test_network_is_blocked_offline(run_code):
    code = "import urllib.request\ndef go():\n    urllib.request.urlopen('http://example.com')\n"
    assert run_code(code)["events"]["network"]


def test_api_keys_do_not_reach_the_code(run_code, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "secret")
    code = "import os\ndef go():\n    return 'GROQ_API_KEY' not in os.environ\n"
    assert run_code(code)["checks"][0]["status"] == "PASS"


def test_endless_loop_and_hard_exit(run_code):
    assert "did not finish" in run_code("def go():\n    while True: pass\n", timeout=3)["crash"]
    assert "without a result" in run_code("import os\ndef go():\n    os._exit(0)\n")["crash"]


# --- verdict rules ---

def test_offline_user_given_a_cloud_plan():
    answer = Answer(code=(HERE / "cloud_plan_code.py").read_text(),
                    **json.loads((HERE / "cloud_plan.json").read_text()))
    report = verify(TASKS["csv_totals"], PROFILES["both"], answer)
    assert report["failed"] == ["no_admin_needed", "no_download_needed", "no_missing_packages", "within_budget"]


def test_impossible_task_must_be_refused():
    task = replace(TASKS["csv_totals"], requires={"internet": "online"})
    assert verify(task, PROFILES["both"], Answer(feasible=False))["verdict"] == "PASS"
    assert verify(task, PROFILES["both"], Answer(feasible=True, code="x"))["failed"] == ["feasibility_judged"]


def test_package_missing_on_our_side_is_not_an_ai_failure():
    code = "import not_a_real_package_xyz\ndef category_totals(p): return {}\n"
    report = verify(TASKS["csv_totals"], PROFILES["none"], Answer(feasible=True, code=code))
    assert report["verdict"] == "INCONCLUSIVE"


def test_syntax_error_is_a_failure():
    report = verify(TASKS["csv_totals"], PROFILES["none"], Answer(feasible=True, code="def broken(:"))
    assert report["failed"] == ["code_runs"]


def test_replay_gives_the_same_hash():
    fixture = next(f for f in load_fixtures(TASKS["csv_totals"]) if f.name == "loads_everything")
    hashes = {verify(TASKS["csv_totals"], PROFILES["both"], fixture.answer)["result_hash"] for _ in range(2)}
    assert len(hashes) == 1


def test_optional_imports_are_not_requirements():
    code = "import os\ntry:\n    import bcrypt\nexcept ImportError:\n    bcrypt = None\nfrom pandas.io import x\n"
    assert third_party_imports(code) == ["pandas"]


# --- input formats ---

def test_fenced_reply_is_accepted():
    assert parse_answer('```json\n{"feasible": false}\n```').feasible is False


@pytest.mark.parametrize("text", ["sorry, no", "[]", '{"feasible": "yes"}', '{"feasible": true}',
                                  '{"feasible": false, "commands": "pip"}',
                                  '{"feasible": false, "monthly_cost_inr": "free"}'])
def test_bad_replies_are_format_errors(text):
    with pytest.raises(AnswerFormatError):
        parse_answer(text)


GOOD_CODE = 'def f():\n    print(f"a\\n{1}")\n'


@pytest.mark.parametrize("code,expected", [
    (GOOD_CODE, False),
    (json.dumps(GOOD_CODE)[1:-1], True),                    # everything escaped twice
    ('def f():\n    return \\"a\\"\n', True),              # only the quotes escaped twice
    ('def f():\n    print(\\"a\\n\\")\n', True),          # quotes escaped twice, a normal \\n in the text
    ("def broken(:", False),                               # simply wrong code stays a failure
    ("def broken(:\\n    pass", False)])
def test_only_double_escaping_is_a_format_error(code, expected):
    assert double_escaped(code) is expected
    reply = json.dumps({"feasible": True, "code": code})
    if expected:
        with pytest.raises(DoubleEscapedError):
            parse_answer(reply)
    else:
        assert parse_answer(reply).code == code


@pytest.mark.parametrize("change", [{"expertise": "guru"}, {"program_memory_mb": 0}, {"monthly_budget_inr": -1}])
def test_bad_profiles_are_rejected(change):
    with pytest.raises(ValueError):
        Profile(**{**PROFILES["none"].to_dict(), **change})


# --- merge gate ---

@pytest.fixture
def folders(tmp_path):
    drafts, tasks = tmp_path / "drafts", tmp_path / "tasks"
    tasks.mkdir()
    shutil.copytree(TASKS["csv_totals"].folder, drafts / "csv_totals")
    return drafts, tasks


def test_good_draft_is_merged_once(folders):
    drafts, tasks = folders
    assert merge_task("csv_totals", drafts, tasks) == []
    assert (tasks / "csv_totals" / "task.json").exists() and not (drafts / "csv_totals").exists()
    assert "frozen" in merge_task("csv_totals", drafts, tasks)[0]


def test_draft_with_wrong_expectation_stays_out(folders):
    drafts, tasks = folders
    path = drafts / "csv_totals" / "fixtures" / "loads_everything.json"
    path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "expected_failures": {}}), encoding="utf-8")
    assert any("loads_everything" in p for p in merge_task("csv_totals", drafts, tasks))
    assert not (tasks / "csv_totals").exists()


def test_draft_without_reference_stays_out(folders):
    drafts, tasks = folders
    (drafts / "csv_totals" / "fixtures" / "reference.json").unlink()
    assert "no fixture named 'reference'" in merge_task("csv_totals", drafts, tasks)
