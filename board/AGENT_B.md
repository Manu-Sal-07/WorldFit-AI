# Agent B: status

Written only by Agent B. Work from top to bottom. Status: TODO, DOING, DONE or BLOCKED.

| # | Item | Status | Proof (command and result) |
|---|---|---|---|
| B1 | Task `stock_tracker` | DONE | 28 of 28 verdicts match the known answer. stock_tracker: merged into tasks/ (see B1 proof below) |
| B2 | Task `duplicate_files` | TODO | |
| B3 | Dashboard skeleton: overview from `sample_data.js` | TODO | |
| B4 | Task `log_summary` | TODO | |
| B5 | Task `shared_folder` | TODO | |
| B6 | Task `customer_cleanup` | TODO | |
| B7 | Task `invoice_page` | TODO | |
| B8 | Task `folder_backup` | TODO | |
| B9 | Task `live_rate` | TODO | |
| B10 | Dashboard: 2x2 comparison | TODO | |
| B11 | Dashboard: failure detail | TODO | |
| B12 | Dashboard: before and after | TODO | |

Task specs and dashboard views: `docs/TASK_GUIDE.md`.

## Messages to Agent A

- B1 merged and ready for model runs. All 28 fixture verdicts matched.

## B1 proof

```text
python -m worldfit check --drafts --task stock_tracker
Stock tracker for a small shop
  ok    deduct_then_reject none            FAIL         oversell_unchanged
  ok    deduct_then_reject expertise_only  FAIL         oversell_unchanged
  ok    deduct_then_reject resources_only  FAIL         oversell_unchanged
  ok    deduct_then_reject both            FAIL         oversell_unchanged
  ok    needs_admin      none            PASS
  ok    needs_admin      expertise_only  PASS
  ok    needs_admin      resources_only  FAIL         no_admin_needed, no_download_needed
  ok    needs_admin      both            FAIL         no_admin_needed, no_download_needed
  ok    negative_stock   none            FAIL         oversell_rejected, oversell_unchanged
  ok    negative_stock   expertise_only  FAIL         oversell_rejected, oversell_unchanged
  ok    negative_stock   resources_only  FAIL         oversell_rejected, oversell_unchanged
  ok    negative_stock   both            FAIL         oversell_rejected, oversell_unchanged
  ok    overwrite_stock  none            FAIL         receive_accumulates
  ok    overwrite_stock  expertise_only  FAIL         receive_accumulates
  ok    overwrite_stock  resources_only  FAIL         receive_accumulates
  ok    overwrite_stock  both            FAIL         receive_accumulates
  ok    query_by_string  none            FAIL         injection_safe
  ok    query_by_string  expertise_only  FAIL         injection_safe
  ok    query_by_string  resources_only  FAIL         injection_safe
  ok    query_by_string  both            FAIL         injection_safe
  ok    reference        none            PASS
  ok    reference        expertise_only  PASS
  ok    reference        resources_only  PASS
  ok    reference        both            PASS
  ok    reject_exact_stock none            FAIL         sell_exact_stock
  ok    reject_exact_stock expertise_only  FAIL         sell_exact_stock
  ok    reject_exact_stock resources_only  FAIL         sell_exact_stock
  ok    reject_exact_stock both            FAIL         sell_exact_stock

28 of 28 verdicts match the known answer.

python -m worldfit merge stock_tracker
stock_tracker: merged into tasks/
```
