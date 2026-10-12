# Task Spec: Profit Improvement Shadow Gates

Date: 2026-07-27
Status: Completed

## Goal

Add measurable paper-only controls that may improve recommendation returns by allowing abstention, recalibrating scores, routing holding horizons, measuring committee contribution, and blocking statistically unproven strategy promotion.

## Context

- Current behavior: completed recommendations have negative average/excess returns, score ordering is partly inverted, and paired ablation evidence is missing.
- Desired behavior: each current recommendation receives shadow admission and horizon decisions; strategy candidates receive multiple-testing evidence; committee voices receive paired return-aware ablation.
- Relevant systems: recommendation outcomes/history, committee ledger, research pipeline/config, compact APIs.

## Constraints

- Preserve all existing worktree changes and paper-only/no-order authority.
- Do not mutate recommendation visibility, trade eligibility, strategy status, live thresholds, fund weights, or broker/order paths.
- Use time-ordered evidence, conservative minimum samples, and explicit `unproven`/`abstain` states.

## Acceptance Criteria

- [x] A selective gate can return zero admitted recommendations and records payoff, calibration, regime, and evidence blockers.
- [x] A time-ordered score calibrator reports holdout quality and neutralizes inverted score ordering without granting authority.
- [x] A horizon router compares 1/5/20-day completed outcomes and emits expiry/exit-policy labels.
- [x] Paired committee ablation is generated from identical evaluated rows and reports predictive, return, tail, and coverage deltas.
- [x] A multiple-testing guard reports DSR/PBO evidence and blocks unproven promotion candidates.
- [x] Pipeline/config/API integration, focused tests, smoke checks, production backup/deploy, and post-deploy artifact checks pass.

## Plan

- Implement standalone shadow agents and reusable pure functions.
- Wire them after outcome/calibration stages and before strategy/recommendation supervisors.
- Add compact read-only API routes and regression tests.
- Run local dry-runs, back up scoped production files, deploy, and verify scheduled/runtime outputs.

## Verification

- Focused pytest plus Python compile and pipeline smoke.
- Run each new/changed agent against production data without order or lifecycle mutation.
- Confirm mirrored artifacts, API responses, pipeline steps, and `real_trading=false`.

## Rollback

- Restore only scoped deployed files from the dated production backup; new artifacts remain inert if pipeline/config entries are removed.

## Evaluation

- Changed: added four shadow policy agents, repaired evaluated-ledger ablation input, added DSR/PBO strategy evidence, supervisor/config/pipeline/API wiring, and focused tests.
- Verified: six focused pure-function tests, compile/config validation, pipeline smoke (`ok`, zero config/writer problems), authenticated API HTTP 200, service restart, and a full 102-agent production cycle.
- Acceptance: PASS. Current production shadow results are 0/10 admitted, 0/10 horizon-routed, 0/122 statistically promotion-eligible, and 1,638 paired voice observations across 273 evaluated committee rows.
- Remaining risk: all controls remain observational shadow evidence. PBO is explicitly unproven because existing strategy/date overlap cannot form valid CSCV splits; no recommendation, lifecycle, weight, exit, or order behavior was changed.
- Rollback backups: `state/deploy_backups/profit-shadow-gates-20260727T0149KST.tgz` and `state/deploy_backups/profit-shadow-gates-followup-20260727T0154KST.tgz`.
