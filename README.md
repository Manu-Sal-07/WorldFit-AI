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

## Test a model

Copy your own Groq key into a file named `.env` in this folder, as `GROQ_API_KEY=...`. Never
commit or share that file. Then:

| Command | What it does |
|---|---|
| `python -m worldfit run --model gpt-oss --repeats 1` | Asks every question not asked yet, except held-out tasks. Safe to stop and repeat |
| `python -m worldfit mitigate --model gpt-oss` | For each failure: asks again, and asks for a repair with the evidence |
| `python -m worldfit held-out --model gpt-oss` | Asks the held-out tasks, with the plain and the guarded prompt |
| `python -m worldfit metrics` | Prints all results with their counts |
| `python -m worldfit export` | Updates the data of the dashboard, `dashboard/index.html` (open it by double-click) |
| `python -m worldfit certificate <run id>` | Writes a readable proof of one failure |
| `python -m worldfit replay --all` | Judges every saved reply again and lists differences. Needs no key |

The models are `openai/gpt-oss-120b` (`gpt-oss`) and `qwen/qwen3.8-27b` (`qwen`), both on Groq.

## Status

All eight tasks, the verifier and the experiment runner are built. The baseline runs of one of the
two models are done and saved in `runs/`. **It is too early to draw conclusions.** See [docs/PLAN.md](docs/PLAN.md) for the plan and
[docs/DESIGN.md](docs/DESIGN.md) for the design and its known limits.
