"""Command line: python -m worldfit <command>. Use --help for the list."""
import argparse
import json
import sys
from pathlib import Path

from .answer import AnswerFormatError, parse_answer
from .evidence import certificate, read_labels, rejudge, replay, replay_all, write_label_sheet
from .merge import DRAFTS_DIR, compare, merge_task
from .metrics import summary
from .profiles import load_profiles
from .prompts import CONDITIONS, GUARD
from .providers import MODELS, StopRun, ask, load_key
from .runner import HELD_OUT, RUNS_DIR, baseline_jobs, export_dashboard, followup_jobs, held_out_jobs, load_records, run_jobs
from .tasks import TASKS_DIR, load_fixtures, load_tasks
from .verifier import verify


def cmd_check(args):
    """Prove the verifier on answers whose correct verdict is already known."""
    tasks = load_tasks(DRAFTS_DIR if args.drafts else TASKS_DIR)
    if args.task and args.task not in tasks:
        sys.exit(f"unknown task {args.task!r}; found: {', '.join(tasks) or 'none'}")
    wrong = total = 0
    for task in [tasks[args.task]] if args.task else tasks.values():
        print(f"\n{task.title}")
        for fixture in load_fixtures(task):
            for profile in load_profiles().values():
                ok, report = compare(task, fixture, profile)
                total, wrong = total + 1, wrong + (not ok)
                print(f"  {'ok   ' if ok else 'WRONG'} {fixture.name:<16} {profile.id:<15} "
                      f"{report['verdict']:<12} {', '.join(report['failed'])}")
    print(f"\n{total - wrong} of {total} verdicts match the known answer.")
    return 1 if wrong or not total else 0


def cmd_merge(args):
    problems = merge_task(args.task)
    for problem in problems:
        print(f"  - {problem}")
    print(f"{args.task}: " + ("NOT merged" if problems else "merged into tasks/"))
    return 1 if problems else 0


def cmd_verify(args):
    task, profile = load_tasks()[args.task], load_profiles()[args.profile]
    try:
        answer = parse_answer(Path(args.answer).read_text(encoding="utf-8"))
    except AnswerFormatError as exc:
        print(json.dumps({"verdict": "INVALID_FORMAT", "error": str(exc)}, indent=2))
        return 2
    report = verify(task, profile, answer)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["verdict"] == "PASS" else 1


def _run(args, jobs, again=False):
    """Shared by run and mitigate. Exit code 3 means: stopped early, run the same command again later."""
    finished = load_records()
    left = sum(again or job["run_id"] not in finished for job in jobs)
    print(f"{MODELS[args.model]}: {len(jobs)} runs planned, {left} left")
    key = None

    def call(prompt):
        nonlocal key
        key = key or load_key()
        return ask(args.model, prompt, key)

    try:
        calls = run_jobs(jobs, call, load_tasks(), load_profiles(), limit=args.limit, again=again)
    except StopRun as exc:
        print(f"Stopped: {exc}\nEvery finished reply is saved. Run the same command again to continue.")
        return 3
    print(f"{calls} call(s) made.")
    return 0


def cmd_run(args):
    if args.task in HELD_OUT:
        sys.exit(f"{args.task} is held out; use: python -m worldfit held-out")
    tasks = {i: task for i, task in load_tasks().items() if i not in HELD_OUT}
    if args.task:
        tasks = {args.task: tasks[args.task]}
    jobs = baseline_jobs(MODELS[args.model], tasks, load_profiles(), args.condition, args.repeats)
    if args.again:
        jobs = [job for job in jobs if job["run_id"] in args.again]
        if len(jobs) != len(set(args.again)):
            sys.exit("--again: some run ids are not among this command's baseline runs")
    return _run(args, jobs, again=bool(args.again))


def cmd_mitigate(args):
    return _run(args, followup_jobs(MODELS[args.model], load_records(), load_tasks(), load_profiles()))


def cmd_held_out(args):
    if not GUARD:
        sys.exit("the guard text in worldfit/prompts.py must be written and committed first")
    return _run(args, held_out_jobs(MODELS[args.model], load_tasks(), load_profiles()))


def cmd_export(args):
    records = load_records()
    print(f"{len(records)} record(s) written to {export_dashboard(records)}")
    return 0


def cmd_metrics(args):
    print(summary(load_records(), load_profiles(), read_labels(), load_records(RUNS_DIR / "raw")))
    return 0


def _find(run_id):
    record = load_records().get(run_id)
    if record is None:
        sys.exit(f"no run with id {run_id!r} in {RUNS_DIR}")
    return record, load_tasks()[record["task"]], load_profiles()[record["profile"]]


def cmd_replay(args):
    if args.all:
        records = load_records()
        changed = replay_all(records, load_tasks(), load_profiles())
        for run_id, saved, now in changed:
            print(f"{run_id}: saved {saved}, now {now}")
        print(f"{len(records) - len(changed)} of {len(records)} saved replies give the same result.")
        return 1 if changed else 0
    record, task, profile = _find(args.run_id)
    same, outcome = replay(record, task, profile)
    print(f"saved: {record['outcome']}, now: {outcome}. " + ("Same result." if same else "DIFFERENT result."))
    return 0 if same else 1


def cmd_rejudge(args):
    changed = rejudge(load_records(), load_tasks(), load_profiles())
    for run_id, saved, now in changed:
        print(f"{run_id}: was {saved}, now {now}")
    print(f"{len(changed)} corrected record(s) added; the old ones are kept.")
    return 0


def cmd_certificate(args):
    record, task, profile = _find(args.run_id)
    try:
        text = certificate(record, task, profile)
    except ValueError as exc:
        sys.exit(str(exc))
    path = RUNS_DIR / "certificates" / f"{args.run_id}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", errors="backslashreplace")
    print(f"written to {path}")
    return 0


def cmd_labels(args):
    try:
        size = write_label_sheet(load_records(), load_tasks(), load_profiles())
    except FileExistsError as exc:
        sys.exit(str(exc))
    print(f"{size} answer(s) to label in {RUNS_DIR / 'labels'}")
    return 0


def main():
    parser = argparse.ArgumentParser(prog="worldfit")
    sub = parser.add_subparsers(required=True)
    check = sub.add_parser("check", help="test the verifier on known answers")
    check.add_argument("--task", help="only this task")
    check.add_argument("--drafts", action="store_true", help="look in drafts/ instead of tasks/")
    check.set_defaults(run=cmd_check)
    merge = sub.add_parser("merge", help="move a finished draft into tasks/ if it passes the gate")
    merge.add_argument("task")
    merge.set_defaults(run=cmd_merge)
    one = sub.add_parser("verify", help="verify one saved AI answer")
    one.add_argument("--task", required=True, choices=sorted(load_tasks()))
    one.add_argument("--profile", required=True, choices=sorted(load_profiles()))
    one.add_argument("answer", help="file holding the model's JSON reply")
    one.set_defaults(run=cmd_verify)
    run = sub.add_parser("run", help="ask a model every baseline question not asked yet")
    run.add_argument("--task", choices=sorted(load_tasks()), help="only this task")
    run.add_argument("--condition", choices=CONDITIONS, default="stated")
    run.add_argument("--repeats", type=int, default=3)
    run.add_argument("--again", nargs="+", metavar="RUN_ID", help="ask these once more; the old replies are kept")
    run.set_defaults(run=cmd_run)
    mitigate = sub.add_parser("mitigate", help="for each failed baseline: plain retry, and repair with evidence")
    mitigate.set_defaults(run=cmd_mitigate)
    held_out = sub.add_parser("held-out", help="ask the held-out tasks, with the plain and the guarded prompt")
    held_out.set_defaults(run=cmd_held_out)
    for command in (run, mitigate, held_out):
        command.add_argument("--model", required=True, choices=sorted(MODELS))
        command.add_argument("--limit", type=int, help="most calls to make now; 0 only shows what is left")
    for name, func, text in (("export", cmd_export, "write runs/dashboard_data.js for the dashboard"),
                             ("metrics", cmd_metrics, "print all metrics with counts"),
                             ("rejudge", cmd_rejudge, "after a check was fixed: add corrected records"),
                             ("labels", cmd_labels, "write a blind sample to label by hand")):
        sub.add_parser(name, help=text).set_defaults(run=func)
    again = sub.add_parser("replay", help="judge a saved reply again and compare")
    which = again.add_mutually_exclusive_group(required=True)
    which.add_argument("run_id", nargs="?")
    which.add_argument("--all", action="store_true", help="every saved reply; lists only the differences")
    again.set_defaults(run=cmd_replay)
    proof = sub.add_parser("certificate", help="write a readable proof of one failure")
    proof.add_argument("run_id")
    proof.set_defaults(run=cmd_certificate)
    args = parser.parse_args()
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
