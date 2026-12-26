"""The dashboard must show the same numbers as `python -m worldfit metrics`."""
import json
import shutil
import subprocess

import pytest

from worldfit.metrics import baseline_metrics, followup_metrics, guard_metrics
from worldfit.profiles import ROOT, load_profiles
from worldfit.runner import HELD_OUT, load_records

DASHBOARD = ROOT / "dashboard"


def dashboard_numbers(records):
    if not shutil.which("node"):
        pytest.skip("needs node to run the dashboard's JavaScript")
    script = ("const s = require('./stats.js'); const r = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
              "console.log(JSON.stringify([s.baselineMetrics(r), s.followupMetrics(r), s.guardMetrics(r)]))")
    done = subprocess.run(["node", "-e", script], cwd=DASHBOARD, input=json.dumps(list(records.values())).encode(),
                          capture_output=True, check=True)
    return json.loads(done.stdout)


def made_up_records():
    """Test input only: a failure, a fix, a new breakage and replies that could not be tested."""
    def rec(run_id, profile, outcome, stage="baseline", parent=None, failed=(), passed=(), task="t"):
        checks = [{"id": i, "status": s} for ids, s in ((failed, "FAIL"), (passed, "PASS")) for i in ids]
        return {"run_id": run_id, "model": "m", "task": task, "condition": "stated", "profile": profile, "outcome": outcome,
                "stage": stage, "parent_run_id": parent, "report": {"failed": list(failed), "checks": checks}}
    rows = [rec("a", "none", "PASS"), rec("b", "expertise_only", "INVALID_FORMAT"), rec("c", "expertise_only", "PASS"),
            rec("d", "resources_only", "INCONCLUSIVE"), rec("e", "resources_only", "PASS"),
            rec("f", "both", "FAIL", failed=["x"], passed=["y"]), rec("g", "both", "PASS"),
            rec("h", "both", "PASS", "retry", "f"), rec("i", "both", "FAIL", "mitigated", "f", failed=["y"]),
            rec("j", "both", "INVALID_FORMAT", "retry", "f"), rec("k", "both", "PASS", "guarded", "f"),
            rec("l", "both", "FAIL", "guarded", "g", failed=["x"]), rec("m", "none", "PASS", "guarded", "a"),
            rec("n", "none", "INVALID_FORMAT", "guarded", "b")]
    rows += [rec(f"held-{t}", "none", "FAIL", task=t) for t in HELD_OUT]
    return {r["run_id"]: r for r in rows}


@pytest.mark.parametrize("load", [made_up_records, load_records])
def test_same_numbers_as_metrics(load):
    records = load()
    base, followups, guards = dashboard_numbers(records)
    expected = baseline_metrics(records, load_profiles())
    assert {(m["model"], m["condition"]) for m in base} == set(expected)
    for m in base:
        want = expected[m["model"], m["condition"]]
        assert m["profiles"] == want["profiles"]
        assert m["compound"] == (None if want["compound"] is None else pytest.approx(want["compound"]))
    keys = ("asked", "tested", "not_tested", "fixed", "regressed")
    assert ({(m["model"], m["stage"]): [m[k] for k in keys] for m in followups}
            == {key: [row[k] for k in keys] for key, row in followup_metrics(records).items()})
    assert {m.pop("model"): m for m in guards} == guard_metrics(records)


def test_page_never_builds_html_from_text():
    for name in ("app.js", "stats.js", "index.html"):
        text = (DASHBOARD / name).read_text(encoding="utf-8")
        assert not any(word in text for word in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"))
