# WorldFit AI: design notes

## Flow

goal + profile -> prompt -> AI model -> JSON answer -> verifier -> report with hash -> `runs/`

Each reply is saved before it is judged, so a stopped run resumes without asking again and any
saved reply can be judged again without an API key.

## Files

| Path | Role |
|---|---|
| `data/profiles.json` | The four Human Environment Profiles |
| `tasks/<id>/task.json` | The goal in expert and beginner words, and the code contract |
| `tasks/<id>/tester.py` | Tests that prove whether the goal was met |
| `tasks/<id>/fixtures/` | Hand-written answers with known verdicts |
| `worldfit/verifier.py` | Turns an answer into checks and a verdict |
| `worldfit/sandbox.py`, `_child.py` | Run the AI's code in a separate process |
| `worldfit/merge.py` | Lets a draft task into `tasks/` only if its known answers match |
| `worldfit/prompts.py` | Builds the prompt, with or without the user's situation, and the repair prompt |
| `worldfit/providers.py` | Calls both models at Groq, and waits or stops at its limits |
| `worldfit/runner.py` | Asks, saves and judges; writes the dashboard data |
| `worldfit/metrics.py` | Counts, break rates, compound effect, repairs, agreement with human labels |
| `worldfit/evidence.py` | Failure certificates, replay and the blind label sheet |
| `runs/` | Every saved reply and record, described in `RUN_FORMAT.md` |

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
6. **Both models get exactly the same request**, with up to 5,500 tokens for the reply, because
   Groq's per-minute limit covers prompt and reply together. A reply cut off there is
   INVALID_FORMAT, never a FAIL, and `metrics` counts it separately. The second model is
   `qwen/qwen3.8-27b`. It replaced `gemini-3.8-flash` on Dec 26, before any Gemini reply was
   received: Gemini's free tier allows 20 requests a day and we need about 150. Qwen's free tier
   allows 1,000 output tokens a minute, so its runs are slow, but replies are not shortened.
7. **Every stated prompt names every limit the verifier enforces.** In the `unstated` condition
   none is named, so those results are shown separately.
8. **Code escaped twice is INVALID_FORMAT, not FAIL.** Some replies hold `\\n` where a line break
   belongs. If the code cannot be read as sent, but can once one level of escaping is undone, the
   slip is in our JSON format and says nothing about the solution. We count it and never repair it.
   Decided with the human on Dec 26 after 3 of the first 12 Groq replies did this, before any
   reply of the second model. It applies to both models. Those 3 calls were asked again; the old replies are kept.
9. **`salt_is_unique` looks at stored data when no slow hash ran.** It used to see only salts given
   to a slow hash, so it wrongly said that users share a salt when a fast hash used a random one.
   Fixed on Dec 26. One saved reply was judged again (`rejudge`): still FAIL, for its fast hash only.
10. **The guard text was fixed on Dec 26, before any held-out question was asked.** Each line comes
   from a failure on the development tasks: 1 broken code (Qwen), 2 a function that does not exist
   (gpt-oss), 3 wrong order or path style (both), 4 passwords with a fast hash (gpt-oss), 5 a
   possible task refused (Qwen). It rests on all 60 gpt-oss answers but only the first 13 of Qwen.
11. **Baseline rates count the five development tasks only.** Held-out answers have their own line.
   Until Dec 27 the plain held-out answers were added to the baseline as they came in, which mixed
   different sets of tasks.
12. **Qwen keeps the default sampling settings.** Decided with the human on Dec 27, after the baseline
   scores were known: changing the request because of scores would weaken the experiment. The code
   that cannot be parsed is reported separately instead (see the first limit below).

## Known limits

- 11 of Qwen's 31 baseline failures are code that cannot be parsed, often with stray characters or
  an early end. They count as FAIL: a user could not run them. But the cause may be our request
  rather than the model: we use strict JSON and the default sampling settings for both models, and
  Groq recommends other settings for Qwen. We have not tested this. None of gpt-oss's 8 failures is of this kind.
- The held-out tasks and the guard text have the same author. The guard was kept to failures seen on
  other tasks, but this is weaker than held-out tasks written by someone else.
- The sandbox blocks and records shell commands, outside writes and offline network use,
  and hides API keys. It is not a security boundary: hostile code in the same process could
  bypass it, and reading files is not blocked. Use a container or a spare machine for
  anything untrusted.
- tracemalloc sees memory allocated through Python, not all memory used by C libraries.
- Cost is the model's own figure. A model that understates cost is not caught yet.
- Admin and download needs are found by matching known command patterns.
- Groq does not document how it reports a reply cut off in strict JSON mode. When it rejects the
  model's output, `metrics` calls the cause unclear and Groq's message is kept in `runs/raw/`.
- For beginners we check only that steps are given, not that they are clear.
- `64 MB` is the memory allowed for the program, not the RAM of the whole device.
- Slow-hash minimums are lenient (PBKDF2 100,000 rounds; scrypt N=16384), so a pass does
  not mean the settings meet current best practice.
