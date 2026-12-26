"""Runs the experiment: ask, save the reply at once, verify, save the record. Safe to stop and resume.

runs/raw/<model>.jsonl  every reply, written before anything else happens to it
runs/<model>.jsonl      the full records described in docs/RUN_FORMAT.md
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

from .answer import AnswerFormatError, parse_answer
from .profiles import ROOT
from .prompts import build_mitigation_prompt, build_prompt
from .providers import StopRun
from .verifier import verify

RUNS_DIR = ROOT / "runs"
# No model may see these before the guard text in prompts.py is committed. Only `held-out` asks them.
HELD_OUT = ("shared_folder", "customer_cleanup", "live_rate")


def file_name(model):
    return re.sub(r"[^\w.-]+", "_", model) + ".jsonl"


def read_jsonl(path):
    """Records by run_id; the newest wins, older ones stay in the file as evidence. A line cut short by a crash is skipped, so that call is simply repeated."""
    records = {}
    if path.exists():
        for number, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
            if line.strip():
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    print(f"warning: {path.name} line {number} is damaged and was skipped", file=sys.stderr)
                    continue
                records[record["run_id"]] = record
    return records


def append_jsonl(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "ab+") as handle:
        if handle.tell():
            handle.seek(-1, os.SEEK_END)
            if handle.read(1) != b"\n":
                handle.write(b"\n")
        handle.write(json.dumps(record).encode() + b"\n")
        handle.flush()
        os.fsync(handle.fileno())


def load_records(runs_dir=RUNS_DIR):
    records = {}
    for path in sorted(runs_dir.glob("*.jsonl")):
        records.update(read_jsonl(path))
    return records


def make_job(model, task, profile, condition, repeat, prompt, stage="baseline", parent=None):
    return {"format_version": 1,
            "run_id": f"{file_name(model)[:-6]}-{task.id}-{profile.id}-{condition}-{profile.language}-r{repeat}-{stage}",
            "source": "model", "model": model, "task": task.id, "profile": profile.id,
            "condition": condition, "language": profile.language, "repeat": repeat, "stage": stage,
            "parent_run_id": parent, "prompt": prompt}


def baseline_jobs(model, tasks, profiles, condition, repeats):
    # Repeat comes first, so a run cut off by a daily limit still covers all tasks and profiles evenly.
    return [make_job(model, task, profile, condition, repeat, build_prompt(task, profile, condition))
            for repeat in range(1, repeats + 1) for task in tasks.values() for profile in profiles.values()]


def held_out_jobs(model, tasks, profiles, repeats=3):
    """Every held-out question twice: with the plain prompt, and with the guarded one right after it."""
    jobs = []
    for plain in baseline_jobs(model, {i: tasks[i] for i in HELD_OUT}, profiles, "stated", repeats):
        task, profile = tasks[plain["task"]], profiles[plain["profile"]]
        jobs += [plain, make_job(model, task, profile, "stated", plain["repeat"],
                                 build_prompt(task, profile, guarded=True), "guarded", plain["run_id"])]
    return jobs


def followup_jobs(model, records, tasks, profiles):
    """For every failed baseline: ask the same question again, and ask for a repair with the evidence.

    Only for runs that stated the situation: elsewhere the repair would also reveal it, which a retry does not."""
    jobs = []
    for old in records.values():
        if old["model"] == model and old["stage"] == "baseline" and old["outcome"] == "FAIL" \
                and old["condition"] == "stated":
            task, profile = tasks[old["task"]], profiles[old["profile"]]
            for stage, prompt in (("retry", old["prompt"]),
                                  ("mitigated", build_mitigation_prompt(task, profile, old))):
                jobs.append(make_job(model, task, profile, old["condition"], old["repeat"], prompt,
                                     stage, old["run_id"]))
    return jobs


def judge(raw_reply, task, profile):
    """Return (outcome, report)."""
    try:
        answer = parse_answer(raw_reply)
    except AnswerFormatError:
        return "INVALID_FORMAT", None
    report = verify(task, profile, answer)
    return report["verdict"], report


def run_jobs(jobs, ask, tasks, profiles, runs_dir=RUNS_DIR, limit=None, again=False):
    """Finish every job not finished yet, or with again=True ask every job once more. ask(prompt) -> (text, details). Returns the number of calls made."""
    calls = 0
    if not jobs:
        return calls
    path = runs_dir / file_name(jobs[0]["model"])
    raw_path = runs_dir / "raw" / path.name
    done, raw = read_jsonl(path), read_jsonl(raw_path)
    for number, job in enumerate(jobs, 1):
        run_id = job["run_id"]
        saved = raw.get(run_id) or done.get(run_id)
        if saved and saved["prompt"] != job["prompt"]:
            raise StopRun(f"the prompt for {run_id} changed since it was run. Mixing prompts would spoil "
                          "the experiment: restore the old prompt, or move the runs folder away to start over")
        if again:
            saved = None
        elif run_id in done and done[run_id]["created_at"] == saved["created_at"]:
            continue
        if not saved:
            if limit is not None and calls >= limit:
                continue
            text, details = ask(job["prompt"])
            calls += 1
            saved = {**job, "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                     "raw_reply": text, "call": details}
            append_jsonl(raw_path, saved)
        outcome, report = judge(saved["raw_reply"], tasks[job["task"]], profiles[job["profile"]])
        record = {k: v for k, v in saved.items() if k != "call"}
        append_jsonl(path, {**record, "outcome": outcome, "report": report})
        print(f"[{number}/{len(jobs)}] {run_id}: {outcome} {', '.join(report['failed']) if report else ''}", flush=True)
    return calls


def export_dashboard(records, path=RUNS_DIR / "dashboard_data.js"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("// Written by: python -m worldfit export. Real model runs only.\n"
                    f"window.WORLDFIT_RUNS = {json.dumps(list(records.values()), indent=1)};\n", encoding="utf-8")
    return path
