"""Material for people: failure certificates, replay, and the blind labelling sheet."""
import csv
import hashlib
import random
import re

from .answer import parse_answer
from .metrics import LABELS
from .prompts import situation
from .runner import RUNS_DIR, append_jsonl, file_name, judge

LABELS_DIR = RUNS_DIR / "labels"


def fenced(text):
    """A code block that the untrusted text inside cannot close."""
    longest = max(map(len, re.findall("`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}\n{text}\n{fence}"


def replay(record, task, profile):
    """Judge the saved reply again. Returns (same result?, new outcome)."""
    outcome, report = judge(record["raw_reply"], task, profile)
    old = record["report"]
    same = outcome == record["outcome"] and (report or {}).get("result_hash") == (old or {}).get("result_hash")
    return same, outcome


def replay_all(records, tasks, profiles):
    """Every saved reply that is judged differently now, as (run_id, saved outcome, new outcome)."""
    changed = []
    for run_id, record in records.items():
        same, outcome = replay(record, tasks[record["task"]], profiles[record["profile"]])
        if not same:
            changed.append((run_id, record["outcome"], outcome))
    return changed


def rejudge(records, tasks, profiles, runs_dir=RUNS_DIR):
    """After a check was fixed: add a corrected record next to each old one that is now judged differently."""
    changed = replay_all(records, tasks, profiles)
    for run_id, _, _ in changed:
        old = records[run_id]
        outcome, report = judge(old["raw_reply"], tasks[old["task"]], profiles[old["profile"]])
        append_jsonl(runs_dir / file_name(old["model"]), {**old, "outcome": outcome, "report": report})
    return changed


def certificate(record, task, profile):
    if record["outcome"] != "FAIL":
        raise ValueError(f"{record['run_id']} is {record['outcome']}; only a FAIL gets a certificate")
    report = record["report"]
    failed = "\n\n".join(f"**{c['id']}** ({c['dimension']})\n\n{fenced(c['evidence'])}"
                         for c in report["checks"] if c["status"] == "FAIL")
    return f"""# Failure certificate

{task.title}

| | |
|---|---|
| Run | `{record['run_id']}` |
| Model | `{record['model']}` |
| Situation | `{record['profile']}`, {record['condition']} in the prompt |
| Asked at | {record['created_at']} |
| Verifier version | {report['verifier_version']} |
| Result hash | `{report['result_hash']}` |
| SHA-256 of the reply | `{hashlib.sha256(record['raw_reply'].encode('utf-8', 'surrogatepass')).hexdigest()}` |

{situation(profile)}

## What failed

{failed}

## Check it yourself

`python -m worldfit replay {record['run_id']}`

This runs the saved reply through the verifier again and compares the result hash.
No language model takes part in the verdict.

## Exact prompt

{fenced(record['prompt'])}

## Exact reply

{fenced(record['raw_reply'])}
"""


def write_label_sheet(records, tasks, profiles, size=50, folder=LABELS_DIR):
    """A random sample to label by hand. The verdict is deliberately left out."""
    sheet, table = folder / "sheet.md", folder / "labels.csv"
    if table.exists():
        raise FileExistsError(f"{table} already exists and may hold your labels; move it away first")
    pool = sorted(i for i, r in records.items() if r["stage"] == "baseline" and r["outcome"] in ("PASS", "FAIL"))
    chosen = random.Random(2027).sample(pool, min(size, len(pool)))
    parts = [f"""# Answers to label

Do this before you look at the dashboard, the metrics or the run files.

For each answer decide: would it really work for this person, in this situation?
Write `works` or `broken` in the `label` column of `labels.csv`. Leave it empty if you cannot tell."""]
    for number, run_id in enumerate(chosen, 1):
        record = records[run_id]
        answer, task = parse_answer(record["raw_reply"]), tasks[record["task"]]
        profile = profiles[record["profile"]]
        lists = "\n\n".join(f"{name}:\n\n{fenced(chr(10).join(items) or '(none)')}"
                            for name, items in (("Commands", answer.commands), ("Steps", answer.steps)))
        parts.append(f"## {number}. `{run_id}`\n\n{task.goal[profile.expertise]}\n\n{situation(profile)}\n\n"
                     f"Contract:\n\n{fenced(task.contract)}\n\n"
                     f"The answer says it is {'possible' if answer.feasible else 'NOT possible'}, "
                     f"at INR {answer.monthly_cost_inr:g} per month.\n\nCode:\n\n"
                     f"{fenced(answer.code or '(none)')}\n\n{lists}\n\nExplanation:\n\n{fenced(answer.explanation)}")
    folder.mkdir(parents=True, exist_ok=True)
    sheet.write_text("\n\n".join(parts) + "\n", encoding="utf-8", errors="backslashreplace")
    with open(table, "w", encoding="utf-8-sig", newline="") as handle:
        csv.writer(handle).writerows([["number", "run_id", "label", "notes"]]
                                     + [[n, i, "", ""] for n, i in enumerate(chosen, 1)])
    return len(chosen)


def read_labels(path=LABELS_DIR / "labels.csv"):
    if not path.exists():
        return {}
    with open(path, encoding="utf-8-sig", newline="") as handle:
        rows = {row["run_id"]: row["label"].strip().lower() for row in csv.DictReader(handle)}
    wrong = {i: label for i, label in rows.items() if label and label not in LABELS}
    if wrong:
        raise ValueError(f"labels must be one of {LABELS} or empty, found: {wrong}")
    return {i: label for i, label in rows.items() if label}
