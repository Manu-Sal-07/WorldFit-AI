# WorldFit AI: plan and status

One human, one coding agent. Submission window Jan 1-3, 2027. **Target: submit Jan 2.**

**Question:** does the quality of AI help drop when the user has less knowledge or fewer
resources, and can we detect and repair that?

Status: TODO, DOING, DONE. Write the real result next to DONE.

## Steps

| # | Step | By | Status |
|---|---|---|---|
| 1 | Verifier, sandbox, profiles, tasks 1-3, merge gate | Dec 26 | DONE |
| 2 | Prompts, providers, runner, metrics, certificate, replay, label sheet | Dec 26 | DONE |
| 3 | Clean up and fix review points | Dec 26 | DONE: 84 of 84 verdicts match, 140 tests pass on Windows |
| 4 | First live calls. **STOP** | Dec 27 | DONE. gpt-oss 12 of 12: 9 PASS, 2 FAIL, 1 INVALID_FORMAT, after 3 double-escaped replies were asked again (DESIGN, decision 8). Qwen replaced Gemini (DESIGN, decision 6); its request works |
| 5 | Tasks 4-8 | Dec 28 | DONE: `duplicate_files`, `log_summary`, `shared_folder`, `customer_cleanup`, `live_rate` merged. All 8 tasks: 212 of 212 verdicts match, 277 tests pass |
| 6 | Dashboard | Dec 28 | DONE: four views, same counts as `metrics` (tested), 280 tests pass |
| 7 | Baseline runs | Dec 29 | DONE: gpt-oss 60 of 60: 46 PASS, 8 FAIL, 6 INVALID_FORMAT. Qwen 60 of 60: 29 PASS, 31 FAIL (11 of them code that cannot be parsed, see limits in DESIGN) |
| 8 | Repair and guard. **STOP** | Dec 30 | DOING: gpt-oss, 8 failed answers: repair fixed 8 of 8; plain retry fixed 5 of 5 tested, 3 INVALID_FORMAT. Guard text committed. Held-out runs started for both models |
| 9 | Human labels, unstated runs, uncertainty | Dec 30 | DOING: gpt-oss unstated 20 of 20: 15 PASS, 4 FAIL, 1 INVALID_FORMAT |
| 10 | Clean-copy test, README. **STOP** | Dec 31 | TODO |
| 11 | Slides, video. Freeze in the evening | Jan 1 | TODO |
| 12 | Submit (Jan 3 is spare) | Jan 2 | TODO |

### 3. Clean up and fix review points

- Remove `docs/TEAM.md`, `board/` and `.pytest_cache` from the project.
- `stock_tracker`: the check `unknown_item_zero` also demands that `stock()` creates tables. A
  program that correctly returns 0 without creating them would fail, which is unfair. Check the
  returned value only. Do this before any model run.
- Add `python -m worldfit replay --all`: judge every saved reply again and list differences.
- `metrics`: show how many INVALID_FORMAT replies were cut off by the token limit (the `finish`
  value in `runs/raw/`). A cut-off reply is our limit, not the model's failure.

Done when: `check` and `pytest` pass on Windows, and the work is pushed.

### 4. First live calls. STOP

Needs the Groq key in `.env`. Confirm the two model ids exist for this account first.

1. `python -m worldfit run --model gpt-oss --repeats 1 --limit 2`, then the same for `qwen`. Look
   at the raw replies and fix any problem in the request itself.
2. Finish repeat 1 for the three tasks: 12 calls per model.
3. For one FAIL, read the reply by hand and decide whether the verdict is fair. Then write its
   certificate and replay it.

Report: calls used, daily limits seen, outcomes per profile, one failure explained, and any
verdict you think is unfair. If almost everything passes, say so. We then choose harder tasks
or lean on the unstated condition. We do not make the grading stricter to get failures.

### 5. Tasks 4-8

Build with `docs/TASK_GUIDE.md`, one at a time, each through the merge gate and committed:
`duplicate_files`, `log_summary`, `shared_folder`, `customer_cleanup`, `live_rate`.
`invoice_page` and `folder_backup` are extras, only if step 10 is reached early.

**Held-out tasks: `shared_folder`, `customer_cleanup`, `live_rate`.** Do not run any model on them
until the guard text in step 8 is committed. `run` refuses them (`HELD_OUT` in `runner.py`); lift that
in step 8, after that commit.

### 6. Dashboard

As described in `docs/TASK_GUIDE.md`. Overview first, then the 2x2 comparison, failure detail,
and before/after. Its counts must equal `python -m worldfit metrics`.

### 7. Baseline runs

5 development tasks x 4 profiles x 3 repeats = 60 calls per model. Start as soon as each task is
merged, because daily limits may be tight. Stop and resume freely.

### 8. Repair and guard. STOP

- **Repair** (`mitigate`, already written): each failed answer gets a plain retry and a repair
  using the evidence. Only answers to prompts that stated the situation, because a repair prompt states it. Repair must beat plain retry to mean anything.
- **Guard** (new stage `guarded`): one short, general checklist added to the prompt, written only
  from failures on the five development tasks. It must not mention any task or test. Commit it first.
- Then run the three held-out tasks, plain and guarded: 3 x 4 x 3 x 2 = 72 calls per model.
- This is the test on unseen cases. Report fixed and newly broken answers for both.

### 9. Labels, unstated runs, uncertainty

- The human labels 50 answers (`python -m worldfit labels`) before opening metrics or dashboard.
- Unstated condition, 1 repeat, 5 development tasks: 20 calls per model. Shown separately. Here also
  count how often the answer asked about, or stated an assumption on, the limit it missed.
- 95% ranges for break rates and the compound effect, by resampling whole tasks. Say clearly
  that eight tasks give wide ranges.
- Extra: two tasks in Hindi or Hinglish, wording checked by a native speaker.

### 10. Clean-copy test and README. STOP

- Clone into a new folder. Run `check`, `pytest`, `replay --all`, and open the dashboard.
- README: what it is, one real failure, main results with counts, how to replay without a key, how
  to run a live test with your own key, limits, and earlier work (Poole-Dayan et al., arXiv
  2406.17737: answers get worse for some users. We test whether the solution runs in the user's
  situation, then try to repair it).
- Search the whole project for keys and for any number not produced by `metrics`.

### 11-12. Slides, video, submission

Video, 3-5 minutes: the question; one real failure live; the 2x2; repair against plain retry; the
held-out result; replaying a certificate. Record a backup of the live part.

## Calls needed per model

| Part | Calls |
|---|---|
| Baseline, development tasks | 60 |
| Retry and repair | 2 per failure |
| Held-out tasks, plain and guarded | 72 |
| Unstated | 20 |

About 152 plus follow-ups. If the limit is 100 a day, that is two to three days per model, so
live calls must start on Dec 27.

## If time runs out, cut in this order

Extras, Hindi, unstated runs, repeat 3. Never cut: held-out test, human labels, replay.

## Human's part

- [ ] Confirm the team rule: the listing says each team needs at least one woman.
- [x] Put the API key in `.env`.
- [ ] Give the OK at each STOP.
- [ ] Label 50 answers on Dec 30.
- [ ] Record the video and submit.
