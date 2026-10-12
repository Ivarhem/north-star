# Task Spec: Apply all current organization recommendations

Date: 2026-07-17
Status: Complete

## Goal

Resolve every current organization and architecture recommendation by implementing missing low-risk research/monitoring behavior, proving already-active controls, and leaving only evidence accumulation as observation—not unowned implementation work.

## Constraints

- Preserve broker/order safety, explicit buy approval, strategy promotion gates, and champion thresholds.
- Do not relax trade eligibility, buy thresholds, or recommendation/fund weights without outcome evidence.
- Preserve unrelated worktree changes and back up production files before deployment.

## Acceptance Criteria

- [x] No scheduled or toolbox agent remains unclassified in organization taxonomy.
- [x] Strategy-context outcomes persist meaningful `fund_style` values when source evidence exists.
- [x] KR audit repair receives auditable KR rows or emits a precise upstream blocker with executable recovery routing.
- [x] Validation priority, fund post-mortem controls, evidence flow, fund suborg summary, and meta-governance order are verified active.
- [x] Guardian/architecture review has no actionable unowned recommendation after a production cycle.
- [x] Targeted tests, compile/config checks, pipeline smoke, and live artifacts pass.

## Plan

- Trace each recommendation to its writer, consumer, and current evidence.
- Patch only missing wiring and taxonomy; add regression coverage.
- Deploy atomically with backups, run focused agents, then re-evaluate the organization.

## Rollback

Restore backed-up config/agent/UI files and rerun the prior pipeline. Generated evidence rows remain inert and do not affect orders.

## Evaluation

- Changed: completed scheduled/toolbox taxonomy; added bounded KR audit fallback; routed weak KR symbol, logic-symbol, and exact logic-context cohorts into recommendation quarantine and validation priority; added runtime-aware Guardian closure for applied KR controls and failed paper-only timeout retests.
- Verified: production KR audit produced 2,000 rows; current validation processed 1,200 combinations and routed seven weak symbols plus nine logics; stop/time-stop retest covered 1,139 baseline samples; organization architecture reports zero unclassified agents.
- Acceptance: production Guardian reports zero patch proposals, zero action-queue items, zero approvals, and no proposed/review-due/approval-required ledger entries. Targeted production tests pass (7/7), compile and prior pipeline smoke checks pass.
- Remaining risk: validation coverage is 4.38%, no strategy currently passes promotion gates, and the best timeout variant still has negative EV. These remain evidence-accumulation observations; thresholds and live-order behavior were not changed.
