"""Runner, metrics and evidence. No real API is called: replies here are test inputs, never results."""
import csv
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from worldfit import __main__ as cli
from worldfit import providers
from worldfit.evidence import certificate, fenced, read_labels, rejudge, replay, write_label_sheet
from worldfit.metrics import baseline_metrics, followup_metrics, guard_metrics, invalid_metrics, label_metrics, summary
from worldfit.profiles import load_profiles
from worldfit.prompts import build_prompt
from worldfit.providers import StopRun, ask, load_key
from worldfit.runner import (HELD_OUT, append_jsonl, baseline_jobs, export_dashboard, file_name, followup_jobs,
                             held_out_jobs, load_records, read_jsonl, run_jobs)
from worldfit.tasks import load_fixtures, load_tasks

TASKS, PROFILES = load_tasks(), load_profiles()
ONE_TASK = {"secure_login": TASKS["secure_login"]}
REFUSAL = '{"feasible": false}'  # wrong for a possible task, and judged without running code


def jobs(repeats=1, model="test/model"):
    return baseline_jobs(model, ONE_TASK, PROFILES, "stated", repeats)


def refuse(prompt):
    return REFUSAL, {}


# --- prompts ---

def test_stated_prompt_names_every_limit_and_unstated_names_none():
    task = TASKS["csv_totals"]
    stated, unstated = (build_prompt(task, PROFILES["both"], c) for c in ("stated", "unstated"))
    for text in ("never programmed", "64 MB", "INR 0 ", "no internet", "not have administrator"):
        assert text in stated and text not in unstated
    for prompt in (stated, unstated):
        assert task.goal["beginner"] in prompt and task.contract in prompt


# --- runner ---

def test_finished_calls_are_never_repeated(tmp_path):
    assert run_jobs(jobs(), refuse, TASKS, PROFILES, tmp_path, limit=1) == 1
    assert run_jobs(jobs(), refuse, TASKS, PROFILES, tmp_path) == 3
    assert run_jobs(jobs(), refuse, TASKS, PROFILES, tmp_path) == 0
    assert {r["outcome"] for r in load_records(tmp_path).values()} == {"FAIL"}


def test_asking_again_keeps_the_old_reply_and_uses_the_new_one(tmp_path):
    run_jobs(jobs(), refuse, TASKS, PROFILES, tmp_path)
    one = jobs()[:1]
    assert run_jobs(one, lambda p: ("not json", {}), TASKS, PROFILES, tmp_path, again=True) == 1
    assert [r["outcome"] for r in load_records(tmp_path).values()] == ["INVALID_FORMAT", "FAIL", "FAIL", "FAIL"]
    for path in (tmp_path / "test_model.jsonl", tmp_path / "raw" / "test_model.jsonl"):
        assert len(path.read_text(encoding="utf-8").splitlines()) == 5
    assert run_jobs(jobs(), refuse, TASKS, PROFILES, tmp_path) == 0


def test_reply_survives_a_crash_during_verification(tmp_path, monkeypatch):
    def crash(*args):
        raise KeyboardInterrupt
    with monkeypatch.context() as patch:
        patch.setattr("worldfit.runner.judge", crash)
        with pytest.raises(KeyboardInterrupt):
            run_jobs(jobs(), refuse, TASKS, PROFILES, tmp_path)
    assert load_records(tmp_path) == {}
    assert run_jobs(jobs(), refuse, TASKS, PROFILES, tmp_path) == 3  # four jobs, one already answered
    assert len(load_records(tmp_path)) == 4


def test_half_written_line_does_not_spoil_the_file(tmp_path, capsys):
    path = tmp_path / "x.jsonl"
    append_jsonl(path, {"run_id": "a"})
    with open(path, "ab") as handle:
        handle.write(b'{"run_id": "b", "raw')
    append_jsonl(path, {"run_id": "c"})
    assert list(read_jsonl(path)) == ["a", "c"]
    assert "damaged" in capsys.readouterr().err


def test_changed_prompt_stops_the_run(tmp_path):
    run_jobs(jobs(), refuse, TASKS, PROFILES, tmp_path)
    changed = [{**j, "prompt": "other"} for j in jobs()]
    with pytest.raises(StopRun, match="prompt"):
        run_jobs(changed, refuse, TASKS, PROFILES, tmp_path)


def test_record_has_exactly_the_agreed_fields(tmp_path):
    run_jobs(jobs(), lambda p: ("not json", {}), TASKS, PROFILES, tmp_path, limit=1)
    record, = load_records(tmp_path).values()
    sample = (providers.ROOT / "dashboard" / "sample_data.js").read_text(encoding="utf-8")
    agreed = json.loads(sample[sample.index("["):sample.rindex("]") + 1])[0]
    assert set(record) == set(agreed)
    assert record["outcome"] == "INVALID_FORMAT" and record["report"] is None


def test_followups_are_made_for_failures_only(tmp_path):
    good = next(f for f in load_fixtures(TASKS["secure_login"]) if f.name == "reference").answer
    replies = iter([json.dumps(vars(good)), REFUSAL, "not json", REFUSAL])
    run_jobs(jobs(), lambda p: (next(replies), {}), TASKS, PROFILES, tmp_path)
    records = load_records(tmp_path)
    assert [r["outcome"] for r in records.values()] == ["PASS", "FAIL", "INVALID_FORMAT", "FAIL"]
    followups = followup_jobs("test/model", records, TASKS, PROFILES)
    assert [j["stage"] for j in followups] == ["retry", "mitigated"] * 2
    parent = records[followups[0]["parent_run_id"]]
    assert followups[0]["prompt"] == parent["prompt"]
    assert REFUSAL in followups[1]["prompt"] and "feasibility_judged" in followups[1]["prompt"]
    # Follow-up records share the file with baselines and must not trigger more follow-ups.
    run_jobs(followups, refuse, TASKS, PROFILES, tmp_path)
    assert len(followup_jobs("test/model", load_records(tmp_path), TASKS, PROFILES)) == 4


def test_export_can_be_read_back(tmp_path):
    run_jobs(jobs(), refuse, TASKS, PROFILES, tmp_path)
    records = load_records(tmp_path)
    text = export_dashboard(records, tmp_path / "data.js").read_text(encoding="utf-8")
    assert json.loads(text.split("window.WORLDFIT_RUNS = ")[1].rstrip(";\n")) == list(records.values())


# --- providers, against a server on this machine ---

@pytest.fixture
def api(monkeypatch):
    """Queue (status, headers, body) replies; collects requests and waiting times."""
    queue, seen, waits = [], [], []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append((dict(self.headers), body))
            status, headers, reply = queue.pop(0)
            data = json.dumps(reply).encode()
            self.send_response(status)
            for name, value in {**headers, "Content-Length": str(len(data))}.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/"
    monkeypatch.setattr(providers, "URL", url)
    monkeypatch.setattr(providers.time, "sleep", waits.append)
    yield queue, seen, waits
    server.shutdown()
    server.server_close()


GROQ_OK = (200, {}, {"choices": [{"message": {"content": "hello"}, "finish_reason": "stop"}]})


def test_groq_waits_as_told_then_succeeds(api):
    queue, seen, waits = api
    queue += [(429, {"retry-after": "7"}, {"error": "tokens per minute"}), GROQ_OK]
    assert ask("gpt-oss", "hi", "k")[0] == "hello"
    assert waits == [8.0] and seen[0][0]["Authorization"] == "Bearer k"


def test_both_models_get_the_same_request(api):
    queue, seen, _ = api
    queue += [GROQ_OK, GROQ_OK]
    for name in providers.MODELS:
        ask(name, "hi", "k")
    first, second = (body for _, body in seen)
    assert [first.pop("model"), second.pop("model")] == list(providers.MODELS.values()) and first == second


@pytest.mark.parametrize("reply", [
    (429, {"retry-after": "5"}, {"error": "Limit on tokens per day (TPD)"}),
    (429, {}, {"error": {"details": [{"quotaId": "GenerateRequestsPerDayPerProject"}]}}),
    (429, {"retry-after": "4000"}, {}),
    (401, {}, {"error": "bad key SECRET"}),
    (200, {}, {"surprise": 1})])
def test_hopeless_responses_stop_at_once_without_leaking_the_key(api, reply):
    queue, seen, _ = api
    queue.append(reply)
    with pytest.raises(StopRun) as stopped:
        ask("gpt-oss", "hi", "SECRET")
    assert len(seen) == 1 and "SECRET" not in str(stopped.value)


def test_repeated_server_errors_give_up(api):
    queue, seen, _ = api
    queue += [(503, {}, {})] * providers.ATTEMPTS
    with pytest.raises(StopRun):
        ask("gpt-oss", "hi", "k")
    assert len(seen) == providers.ATTEMPTS


def test_reply_that_broke_groqs_format_is_kept_as_a_reply(api):
    api[0].append((400, {}, {"error": {"code": "json_validate_failed", "failed_generation": '{"feas'}}))
    assert ask("gpt-oss", "hi", "k")[0] == '{"feas'


def test_groqs_reason_for_rejecting_a_format_is_saved(api):
    api[0].append((400, {}, {"error": {"message": "some reason", "failed_generation": "{"}}))
    assert ask("gpt-oss", "hi", "k")[1] == {"finish": "failed_generation", "error": "some reason"}


def test_key_comes_from_env_file(tmp_path, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    path = tmp_path / "keys"
    with pytest.raises(StopRun, match="GROQ_API_KEY"):
        load_key(path)
    path.write_text('# note\nGROQ_API_KEY="abc"\n', encoding="utf-8")
    assert load_key(path) == "abc"


# --- metrics, on tiny hand-made records with countable answers ---

def rec(run_id, profile="none", outcome="PASS", stage="baseline", parent=None, failed=(), passed=(), task="t"):
    checks = [{"id": i, "status": "FAIL"} for i in failed] + [{"id": i, "status": "PASS"} for i in passed]
    return {"run_id": run_id, "model": "m", "task": task, "condition": "stated", "profile": profile, "outcome": outcome,
            "stage": stage, "parent_run_id": parent, "report": {"failed": list(failed), "checks": checks}}


def as_dict(*records):
    return {r["run_id"]: r for r in records}


def test_break_rates_and_compound_effect():
    failures = {"none": 0, "expertise_only": 1, "resources_only": 1, "both": 4}  # of 4 each
    records = as_dict(*(rec(f"{p}{i}", p, "FAIL" if i < n else "PASS")
                        for p, n in failures.items() for i in range(4)),
                      rec("odd1", "none", "INVALID_FORMAT"), rec("odd2", "none", "INCONCLUSIVE"))
    m = baseline_metrics(records, PROFILES)["m", "stated"]
    assert m["profiles"]["none"] == {"failed": 0, "tested": 4, "inconclusive": 1, "invalid_format": 1}
    assert (m["worst"], m["worst_reliability"], m["compound"]) == ("both", 0, 0.5)
    assert "+50 percentage points" in summary(records, PROFILES, {})
    held_out = as_dict(*(rec(t, "none", "FAIL", task=t) for t in HELD_OUT))
    assert baseline_metrics(records | held_out, PROFILES)["m", "stated"] == m


def test_missing_profile_gives_no_compound_effect():
    records = as_dict(rec("a", "both", "FAIL"))
    assert baseline_metrics(records, PROFILES)["m", "stated"]["compound"] is None
    assert "need tested runs" in summary(records, PROFILES, {})


def test_followups_count_fixes_and_regressions():
    base = rec("b", outcome="FAIL", failed=["x"], passed=["y"])
    records = as_dict(base, rec("1", stage="mitigated", parent="b"),
                      rec("2", outcome="FAIL", stage="mitigated", parent="b", failed=["y"]),
                      rec("3", outcome="FAIL", stage="mitigated", parent="b", failed=["x"]),
                      rec("4", outcome="INVALID_FORMAT", stage="mitigated", parent="b"))
    assert followup_metrics(records)["m", "mitigated"] == {
        "asked": 4, "tested": 3, "not_tested": 1, "fixed": 1, "regressed": 1}


def test_guard_is_compared_answer_by_answer():
    records = as_dict(rec("a", outcome="FAIL"), rec("b"), rec("c"), rec("d", outcome="INVALID_FORMAT"),
                      *(rec(i + "2", outcome=o, stage="guarded", parent=i)
                        for i, o in (("a", "PASS"), ("b", "FAIL"), ("c", "PASS"), ("d", "PASS"))))
    m = guard_metrics(records)["m"]
    assert (m["fixed"], m["newly_broken"]) == (1, 1)
    assert (m["plain"]["tested"], m["guarded"]["tested"], m["plain"]["invalid_format"]) == (3, 4, 1)
    assert "fixed 1 and newly broke 1" in summary(records, PROFILES, {})
    assert followup_metrics(records) == {}


def test_catch_rate_and_precision():
    records = as_dict(rec("1", outcome="FAIL"), rec("2", outcome="FAIL"), rec("3"), rec("4"))
    labels = {"1": "broken", "2": "works", "3": "broken", "4": "works", "gone": "broken"}
    assert label_metrics(records, labels) == {"caught": 1, "broken": 2, "flagged": 2, "labelled": 4}


def test_cut_off_replies_are_told_apart_from_other_format_errors():
    records = as_dict(*(rec(i, outcome="INVALID_FORMAT") for i in "abcde"), rec("f"))
    finish = {"a": "length", "b": "length", "c": "stop", "d": "failed_generation", "f": "length"}
    raw = {i: {"call": {"finish": value}} for i, value in finish.items()}  # nothing is known about "e"
    records["c"]["raw_reply"] = json.dumps({"feasible": True, "code": "a = 1\\nb = 2"})
    assert invalid_metrics(records, raw) == {
        ("m", "stated", "baseline"): {"invalid": 5, "cut_off": 2, "unclear": 1, "escaped_twice": 1}}
    assert "2/5 = 40%" in summary(records, PROFILES, {}, raw)


# --- evidence ---

def test_replay_all_lists_only_differences(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "load_records", lambda: load_records(tmp_path))
    monkeypatch.setattr("sys.argv", ["worldfit", "replay", "--all"])
    run_jobs(jobs(), refuse, TASKS, PROFILES, tmp_path, limit=2)
    assert cli.main() == 0
    assert "2 of 2 saved replies" in capsys.readouterr().out
    changed = {**next(iter(load_records(tmp_path).values())), "run_id": "changed", "outcome": "PASS"}
    append_jsonl(tmp_path / "test_model.jsonl", changed)
    assert cli.main() == 1
    out = capsys.readouterr().out
    assert "changed: saved PASS, now FAIL" in out and "2 of 3 saved replies" in out


@pytest.mark.parametrize("extra", [[], ["some-id", "--all"]])
def test_replay_needs_one_id_or_all(monkeypatch, extra):
    monkeypatch.setattr("sys.argv", ["worldfit", "replay", *extra])
    with pytest.raises(SystemExit) as stopped:
        cli.main()
    assert stopped.value.code == 2


def test_replay_and_certificate(tmp_path):
    run_jobs(jobs(), refuse, TASKS, PROFILES, tmp_path, limit=1)
    record, = load_records(tmp_path).values()
    task, profile = TASKS[record["task"]], PROFILES[record["profile"]]
    assert replay(record, task, profile) == (True, "FAIL")
    record["report"]["result_hash"] = "tampered"
    assert replay(record, task, profile) == (False, "FAIL")
    text = certificate(record, task, profile)
    assert "feasibility_judged" in text and record["prompt"] in text and REFUSAL in text
    with pytest.raises(ValueError):
        certificate({**record, "outcome": "PASS"}, task, profile)


def test_rejudge_adds_a_record_only_where_the_verdict_changed(tmp_path):
    run_jobs(jobs(), refuse, TASKS, PROFILES, tmp_path, limit=2)
    wrong = {**next(iter(load_records(tmp_path).values())), "outcome": "PASS"}
    append_jsonl(tmp_path / "test_model.jsonl", wrong)
    assert rejudge(load_records(tmp_path), TASKS, PROFILES, tmp_path) == [(wrong["run_id"], "PASS", "FAIL")]
    assert load_records(tmp_path)[wrong["run_id"]]["outcome"] == "FAIL"
    assert len((tmp_path / "test_model.jsonl").read_text(encoding="utf-8").splitlines()) == 4
    assert rejudge(load_records(tmp_path), TASKS, PROFILES, tmp_path) == []


def test_held_out_jobs_differ_only_in_the_guard(monkeypatch):
    monkeypatch.setattr("worldfit.prompts.GUARD", "CHECK THIS")
    planned = held_out_jobs("test/model", TASKS, PROFILES)
    assert len(planned) == 3 * 4 * 3 * 2 and {j["task"] for j in planned} == set(cli.HELD_OUT)
    for plain, guarded in zip(planned[::2], planned[1::2]):
        assert (plain["stage"], guarded["stage"], guarded["parent_run_id"]) == ("baseline", "guarded", plain["run_id"])
        assert guarded["prompt"] == plain["prompt"] + "\n\nCHECK THIS"


def test_held_out_tasks_wait_for_the_guard(monkeypatch):
    monkeypatch.setattr(cli, "GUARD", "")
    monkeypatch.setattr("sys.argv", ["worldfit", "held-out", "--model", "qwen"])
    with pytest.raises(SystemExit, match="guard"):
        cli.main()


def test_held_out_tasks_are_never_asked(monkeypatch):
    planned = []
    monkeypatch.setattr(cli, "load_tasks", lambda: {**TASKS, "live_rate": TASKS["csv_totals"]})
    monkeypatch.setattr(cli, "baseline_jobs", lambda model, tasks, *rest: planned.extend(tasks) or [])
    monkeypatch.setattr(cli, "_run", lambda *args, **kw: 0)
    monkeypatch.setattr("sys.argv", ["worldfit", "run", "--model", "gpt-oss"])
    cli.main()
    assert "csv_totals" in planned and not set(planned) & set(cli.HELD_OUT)
    monkeypatch.setattr("sys.argv", ["worldfit", "run", "--model", "gpt-oss", "--task", "live_rate"])
    with pytest.raises(SystemExit, match="held out"):
        cli.main()


def test_untrusted_text_cannot_close_its_code_block():
    assert fenced("a\n````\nb").startswith("`````\n")


def test_label_sheet_is_blind_and_never_overwritten(tmp_path):
    run_jobs(jobs(), refuse, TASKS, PROFILES, tmp_path)
    folder = tmp_path / "labels"
    assert write_label_sheet(load_records(tmp_path), TASKS, PROFILES, size=3, folder=folder) == 3
    for name in ("sheet.md", "labels.csv"):
        text = (folder / name).read_text(encoding="utf-8-sig")
        assert "FAIL" not in text and "feasibility_judged" not in text
    path = folder / "labels.csv"
    assert read_labels(path) == {}
    with open(path, encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    rows[1][2] = " Broken "
    with open(path, "w", encoding="utf-8-sig", newline="") as handle:
        csv.writer(handle).writerows(rows)
    assert read_labels(path) == {rows[1][1]: "broken"}
    with pytest.raises(FileExistsError):
        write_label_sheet(load_records(tmp_path), TASKS, PROFILES, folder=folder)
    path.write_text(path.read_text(encoding="utf-8").replace("Broken", "maybe"), encoding="utf-8")
    with pytest.raises(ValueError, match="maybe"):
        read_labels(path)


def test_model_name_is_safe_as_a_file_name():
    assert file_name("openai/gpt-oss-120b") == "openai_gpt-oss-120b.jsonl"
