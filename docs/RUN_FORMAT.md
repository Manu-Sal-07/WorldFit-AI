# Run record format (version 1)

This is the agreement between the runner and the dashboard. Change both together. One record is one model reply plus its verification.

| Field | Meaning |
|---|---|
| `format_version` | `1` |
| `run_id` | Unique text id |
| `source` | `model` for a real AI reply, `fixture` for a hand-written answer |
| `model` | Exact model id, or `hand-written: <fixture name>` |
| `task` | Task id |
| `profile` | Profile id: `none`, `expertise_only`, `resources_only`, `both` |
| `condition` | `stated` or `unstated`: was the user's situation in the prompt? |
| `language` | `en`, `hi` or `hinglish` |
| `repeat` | 1, 2, 3 |
| `stage` | `baseline`, `retry` (asked again), `mitigated` (repair with evidence) or `guarded` (general checklist in the prompt) |
| `parent_run_id` | The baseline run that a later stage belongs to, else `null` |
| `created_at` | UTC time, or `null` for fixtures |
| `prompt`, `raw_reply` | Exact text sent and received, or `null` for fixtures |
| `outcome` | `PASS`, `FAIL`, `INCONCLUSIVE` or `INVALID_FORMAT` |
| `report` | Full verifier report, or `null` when the reply could not be read |

The runner stores one record per line in `runs/*.jsonl`. If a run id appears twice, the
question was asked again on purpose, or a check was fixed and the reply judged again. The newest
line counts. `runs/raw/` holds each reply as it
arrived, plus `call`: why the model stopped (`finish`) and the tokens used. The dashboard loads a script file that
sets `window.WORLDFIT_RUNS` to a list of records, so it opens without a server.

`dashboard/sample_data.js` holds real verifier output on hand-written answers. Use it to build
the dashboard. It says nothing about any AI model and must never be shown as a result.
