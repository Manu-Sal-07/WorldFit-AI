# WorldFit AI: build plan

One person with two coding agents; the split is in [TEAM.md](TEAM.md). Submission window: Jan 1-3, 2027. Target: submit on Jan 2.

## Question

Does the quality of AI help drop when the user has less knowledge or fewer resources,
and can we detect and repair that?

## Phases

| Phase | Dates | Done when | Status |
|---|---|---|---|
| 1. Profiles, 2 tasks, verifier | Dec 26-27 | Reference answers pass, bad ones fail for the right reason | Done Dec 26 |
| 2. Prompts and model runner | Dec 27-28 | A real AI failure is caught end to end | Next |
| 3. All 10 tasks, baseline runs, hand labels | Dec 28-30 | Results saved and replayable | |
| 4. Mitigation and retest | Dec 31 | Before/after includes unseen cases | |
| 5. Dashboard and failure certificate | Jan 1 | A judge can use it unaided | |
| 6. Video, README, slides | Jan 2 | Submitted. Jan 3 is buffer | |

## Experiment

- 10 tasks x 4 profiles x 2 models x 3 repeats = 240 baseline runs.
- Profiles form a 2x2: no barrier, expertise only, resources only, both.
- The compound effect exists only if "both" is worse than the two separate drops added
  together. Finding no effect is a valid result and will be reported.
- Constraints are tested both stated in the prompt and left unstated. Start with stated;
  add unstated on a subset, because it uses extra runs.
- Mitigation is compared with simply asking the model again.
- About 50 answers are labelled by hand before seeing the verdict, for catch rate and precision.
- Hindi or Hinglish prompts on a few tasks, each checked by a native speaker.

## Free-tier limits

Some reports say Groq cut its free tier to 100 requests per model per day on Dec 14, 2026.
Check the Limits page in your own Groq console and in Google AI Studio. The runner must
save every reply at once, never repeat a finished call, and resume the next day. At
100 per day, 120 baseline calls on one model take two days, so runs start by Dec 29.

## Metrics

Break rate; catch rate and precision; worst-environment reliability; compound barrier
effect; mitigation success with regressions. Always shown with counts.

## Left out on purpose

Everyday digital assistance domain, small-business domain (unless time allows), user
accounts, database server, more than two models.
