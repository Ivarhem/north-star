# Daily review ledger lifecycle guard

Status: Complete (trial running; promotion intentionally deferred)

## Goal

Stop verified active-control observations from creating false open work, while preserving running v2 trials until an evidence receipt evaluates them.

## Evidence and prediction

- Compact guardian run `2026-08-07T13:28:39Z` shows `fund_post_mortem_controls_active`, yet its ledger item reopened `closed -> observing` at repeat 1077.
- Trial `improvement_d6e0d10b3553` was incorrectly closed from `running` because the generic breaker reused the item's 68 pre-trial repeats instead of a trial-local observation count.
- Prediction: after the patch, the active-control item is terminal by default and a running trial remains running across a later guardian merge. Falsifier: either item reopens/closes incorrectly or a changed risk action is suppressed.

## Acceptance

- Focused tests cover verified active-control closure, changed-risk non-suppression, and running-trial preservation.
- Full improvement-loop tests pass locally and remotely.
- Diff touches only guardian classification/lifecycle tests and this spec; no order, broker, credential, threshold, weight, gate, schedule, or config path.
- Deployment has a scoped backup and exact post-deploy hashes.

## Rollback

Restore the backed-up guardian and test files, rerun the focused suite, and restore only the evidence-ledger snapshot if the trial state or safety classification regresses.

## Evaluation

- PASS: local 20-test and remote 17-test focused suites passed; the missing-control boundary remains `proposed`.
- PASS: remote diff was scoped to guardian lifecycle/classification lines plus a new test and this spec; deployed hashes were recorded.
- PASS: receipt mode is `0600`; the executor processed one new v2 receipt and the next guardian merge kept it `running` with trial-local observation count 1.
- Deferred: evaluate after three later distinct compact runs; no same-run promotion. The pre-existing continuity trial remains closed by the historical bug and needs a separate evidence-compatible recovery decision.
