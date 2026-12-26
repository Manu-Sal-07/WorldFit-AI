# Working rules

One coding agent builds this project for one human. `docs/PLAN.md` is the plan and the only
status list. Read it, `docs/DESIGN.md` and `docs/RUN_FORMAT.md` at the start of every session.

## How to work

1. Take the first step in `docs/PLAN.md` that is not done. Do only that step.
2. Before writing code for a step, say in a few lines what you will change and how you will
   prove it works.
3. Finish with `python -m worldfit check` and `python -m pytest`. Then update the step's status
   and result in `docs/PLAN.md`, commit, and push.
4. At a step marked **STOP**, report to the human and wait for an OK.

## Honesty rules

- Never invent results: no made-up scores, model replies or sample numbers anywhere.
- Never weaken a test, or edit an expected verdict, just to make a check pass. Find the cause.
- Never change a task, prompt or check because of how a model scored on it. If a check is
  truly unfair, explain why, fix it, and rerun every affected call for all models.
- Never fill in the human's labels, and never show them the verdicts before they finish.
- Report a result that goes against our idea as plainly as one that supports it.

## Code rules

- Python 3.10+, standard library only. pytest is the one dev dependency.
- Must work on Windows and Linux: open text files with `encoding="utf-8"`, close files and databases.
- Never open, print or commit `.env`. The program reads the keys itself.
- `runs/` is evidence: never edit or delete a saved record. It belongs in git.
- Keep code short and plain. Add nothing the plan does not ask for.
