# Who does what

One human, two coding agents. Every piece of work has exactly one owner.

| | Agent A (Claude app) | Agent B (IDE) | Human |
|---|---|---|---|
| Owns | `worldfit/`, `data/`, `runs/`, `tests/`, `docs/`, `AGENTS.md`, `README.md`, `board/AGENT_A.md` | `drafts/`, `dashboard/`, `board/AGENT_B.md` | `.env`, when to push, submission |
| Builds | Prompts, model runner, metrics, mitigation, certificate, replay | Tasks 3-10, then the dashboard | Runs model calls, labels 50 answers, records the video |
| Must not build | Tasks 3-10, dashboard | Anything that calls a model, computes metrics or changes the verifier | |

`tasks/` is written only by the merge command. A merged task is frozen, because model runs
depend on it. The two agents meet at `docs/TASK_GUIDE.md` and `docs/RUN_FORMAT.md`.

## Merge early: checkpoints

| # | When | What is joined | Proof |
|---|---|---|---|
| M1 | Dec 27, first task done | `stock_tracker` goes through the merge gate | `python -m worldfit merge stock_tracker` says merged |
| M2 | Every task after that, the same hour | One task at a time, never a batch | Same command |
| M3 | Dec 28, first real model runs exist | Dashboard skeleton opens a real run file | Overview shows the right counts |
| M4 | Dec 30 | Before/after view opens real mitigation runs | Counts match Agent A's metrics command |
| M5 | Dec 31 | Whole project on a clean copy | `check`, `pytest` and the dashboard all work |
| Freeze | Jan 1, evening | Bug fixes only after this | Submit Jan 2 |

Agent B builds a bare dashboard skeleton right after task 4, so M3 is possible on Dec 28.

## If something clashes

The human decides. Until then both agents leave the disputed file alone and continue with
other items.
