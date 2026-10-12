# Cash-flow Economic Classification

Status: Completed

## Goal

Separate the fresh BankSalad aggregate into economically meaningful buckets so
gross spending is not mislabeled as avoidable leakage.

## Scope

- Analyze the local export through 2026-07-29 without emitting raw rows.
- Distinguish controllable consumption, debt/financial obligations, recurring
  essentials, medical/one-off candidates, subscriptions/digital spend, possible
  settlement duplication, and unresolved amounts.
- Add reusable deterministic classification and an aggregate-only report.
- Update the North Star only from verified aggregate evidence.

## Acceptance

- Bucket totals reconcile exactly to analyzer-classified spending.
- Monthly economic buckets are reproducible and tested on synthetic rows.
- Possible duplicate settlements remain a review bucket, never silently removed.
- No raw transactions, account numbers, credentials, or external finance access.
- Peer review is attempted; validation and relevant tests pass.

## Safety and rollback

- Local read-only analysis of the export; only code, aggregate reports, tests,
  and compact status may change.
- No banking calls, financial orders, blanket savings claims, or owner nudges.
- Restore changed files from the task backup if reconciliation or validation fails.

## Evaluation

- Changed: added a deterministic economic classifier, synthetic tests, usage
  notes, an aggregate report, and aligned North Star/axis-objective state.
- Verified: 72,493,701 KRW classified spending reconciles with zero difference;
  classifier tests, legacy analyzer smoke test, North Star validator, bridge
  syntax, all 58 bridge tests, and watchdog dry-run pass.
- Decision: debt service appears to be the primary cash-flow pressure, but the
  principal/interest split remains unverified. Possible card settlements remain
  included and are not claimed as savings.
- Acceptance: PASS.
- Peer review: attempted; the hook returned no review body and was treated as a
  non-fatal unavailable reviewer.
- Rollback backup: `/tmp/north-star-economic-classification-20260730-000316`.
