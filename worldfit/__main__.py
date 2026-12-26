"""Command line: python -m worldfit check | merge | verify"""
import argparse
import json
import sys
from pathlib import Path

from .answer import AnswerFormatError, parse_answer
from .merge import DRAFTS_DIR, compare, merge_task
from .profiles import load_profiles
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
    args = parser.parse_args()
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
