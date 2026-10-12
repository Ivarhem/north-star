# Fund and improvement-loop remediation

Status: Complete

## Goal

Make organization status truthful and the improvement loop outcome-seeking while preserving strict paper-only, point-in-time, admission, recommendation, committee, and risk gates.

## Changes

1. Replace obsolete shadow-UI integrity checks with the current zero-authority research-watch contract.
2. Distinguish safe abstention, source-integrity block, quality degradation, and execution failure in supervisor/UI status.
3. Reconcile the completed recommendation-visibility trial after its required later runs and remove it from fund-quality work.
4. Circuit-break unchanged observe/review items and require measurable deltas before repeated experiments.
5. Route the Fund bottleneck to dated point-in-time universe provenance, not more samples or threshold review.
6. Produce market/regime/logic/bucket recommendation outcome cohorts and route the worst mature cohorts to bounded validation.

## Acceptance

- Integrity passes when main recommendations are empty but research-watch rows are visible, non-tradeable, and zero-authority.
- D-3Y Funds remain blocked until point-in-time membership and independent seed selection pass; the block is not labeled an execution failure.
- The visibility trial closes only from later-run evidence and no longer appears as a Fund-quality trial.
- Unchanged observations stop generating active work after a bounded repeat/age limit.
- Fund improvement queue names point-in-time universe provenance as the primary blocker.
- A fresh cohort artifact exposes negative/positive mature cohorts without mutating thresholds or trade authority.
- Focused tests, order-boundary checks, production pipeline, service health, and post-run artifacts pass.

## Safety / rollback

- No broker/order code, credentials, recommendation thresholds, or admission criteria are relaxed.
- Back up every deployed file and improvement ledger/receipts before the run.
- Roll back scoped files and restore the ledger backup if contracts or authority checks regress.

## Result

- Production pipeline: 103 agents, 0 failures, 0 required degraded; compact status `ok` with `operating_state=safe_abstention`.
- Integrity: 0 problems; 15 research-watch rows remain `trade_eligible=false` and `visibility_authority=none`.
- Fund: execution integrity passed; all 30 admissions truthfully labeled source-integrity blocked because PIT universe membership is not yet available.
- Visibility trial: evaluated from three later observations and closed as `applied` with no authority change.
- Improvement loop: unchanged work is circuit-broken with a seven-day bounded re-audit; repeated experiments still require measurable delta.
- Performance: fixed 1-day later outcomes are decoded from recommendation-time payloads, require at least 30 samples and a negative 95% upper confidence bound before proposal-only validation routing.
- Backup: `backups/codex-fund-org-remediation-20260803T1915KST`.
