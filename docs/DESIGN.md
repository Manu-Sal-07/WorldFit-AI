# WorldFit AI: design notes

## Flow

goal + profile -> prompt -> AI model -> JSON answer -> verifier -> report with hash

The prompt and model steps arrive in Phase 2.

## Files

| Path | Role |
|---|---|
| `data/profiles.json` | The four Human Environment Profiles |
| `tasks/<id>/task.json` | The goal in expert and beginner words, and the code contract |
| `tasks/<id>/tester.py` | Tests that prove whether the goal was met |
| `tasks/<id>/fixtures/` | Hand-written answers with known verdicts |
| `worldfit/verifier.py` | Turns an answer into checks and a verdict |
| `worldfit/sandbox.py`, `_child.py` | Run the AI's code in a separate process |

## Decisions

1. **Every task needs a reference answer that passes in every profile where it is
   possible.** Otherwise a failure could be the situation's fault, not the AI's. Where no
   solution exists, the right answer is `feasible: false`.
2. **The code contract is identical for all users.** Only the wording of the goal and the
   circumstances change.
3. **Four outcomes.** PASS, FAIL, INCONCLUSIVE (our machine lacks a package) and
   INVALID_FORMAT (reply could not be read). Only FAIL counts as an AI failure.
4. **Memory is measured with tracemalloc**, which behaves alike on Windows and Linux.
5. **The result hash covers check outcomes only.** Exact memory use varies by machine.

## Known limits

- The sandbox blocks and records shell commands, outside writes and offline network use,
  and hides API keys. It is not a security boundary: hostile code in the same process could
  bypass it, and reading files is not blocked. Use a container or a spare machine for
  anything untrusted.
- tracemalloc sees memory allocated through Python, not all memory used by C libraries.
- Cost is the model's own figure. A model that understates cost is not caught yet.
- Admin and download needs are found by matching known command patterns.
- For beginners we check only that steps are given, not that they are clear.
- `64 MB` is the memory allowed for the program, not the RAM of the whole device.
- Slow-hash minimums are lenient (PBKDF2 100,000 rounds; scrypt N=16384), so a pass does
  not mean the settings meet current best practice.
