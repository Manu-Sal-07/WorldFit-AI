# WorldFit AI

**Does an AI's answer still work for someone with less knowledge, memory, money or access?**

WorldFit gives an AI model the same goal in different human circumstances, runs the
code it writes, and records what fails. No language model takes part in any verdict.

GHCI 27 Hackathon, Problem Statement 3: Break the Machine.

## Run it

Needs Python 3.10 or newer. There is nothing else to install.

```
python -m worldfit check
```

This tests the verifier on hand-written answers whose correct verdict is known. Every
line should say `ok`. To verify one saved AI reply:

```
python -m worldfit verify --task csv_totals --profile both reply.json
```

Run the full test suite with `pip install pytest`, then `python -m pytest`.

## Status

Phase 1 is done: profiles, two tasks and the verifier. No AI model has been tested yet,
so there are no results to report. See [docs/PLAN.md](docs/PLAN.md) and
[docs/DESIGN.md](docs/DESIGN.md).
