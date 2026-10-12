# Task Spec: Fund core continuity and improvement gates

Date: 2026-08-05
Status: Complete

## Goal

Keep the Fund research engine operational while PIT/admission authority remains fail-closed, and prevent future improvements from being promoted when prerequisites are absent or a core capability collapses without an isolated fallback.

## Context

- Production has 30 current funds, but all are `blocked_source_integrity`; PIT coverage is 0/728 and admitted/performance/consensus outputs are zero.
- Official KRX historical membership is not ingested and production has no KRX credentials. Current-universe data must never be relabeled as historical authority.
- The public price-replay mirror is older than the canonical latest state.
- Improvement receipt v2 checks outcomes and safety, but does not require prerequisite readiness or core-operation continuity.

## Constraints

- Preserve PIT, admission, committee, recommendation, trade, and real-order fail-closed gates.
- Research-only rows must have zero ranking, recommendation, promotion, allocation, and order authority.
- Do not synthesize authoritative history or weaken source-integrity checks.
- Preserve v1 history and already-running v2 trials; enforce the new contract on newly started trials and their subsequent evaluation/promotion.
- Preserve unrelated dirty-worktree changes.

## Acceptance Criteria

- [x] Source-blocked funds remain excluded from formal evaluations/ranking but appear in a separate research-evaluation lane with explicit zero authority.
- [x] Fund status distinguishes `safety_blocked_research_active`, runtime failure, stale data, and normal operation; the root cause is shown once.
- [x] Canonical/static price-replay mirrors have matching content and PIT metadata after a successful write.
- [x] New v2 trials without prerequisite and core-continuity contracts are rejected.
- [x] Evaluation requires later-run continuity evidence; promotion rejects failed prerequisites, core regression, or authority leakage.
- [x] Guardian emits an actionable high-severity finding when formal Fund output is zero and no safe research fallback/remediation is active.
- [x] Unit, contract, pipeline shadow, authority-boundary, production health, and post-run state checks pass.

## Plan

- Add a zero-authority research evaluation output beside formal admitted evaluations.
- Add root-cause Fund health semantics and mirror parity checks.
- Extend receipt v2 validation and guardian continuity diagnostics.
- Run tests and a no-order shadow pipeline, then back up, deploy, rerun, and inspect business gates.

## Verification

- Focused unit and contract tests for Fund provenance/evaluator and improvement executor/guardian.
- Static/UI syntax and contract tests.
- Production pipeline stage run with no order path, followed by artifact and agent-run inspection.
- Hash parity for canonical and public mirrors.

## Rollback

- Restore scoped files and production artifacts from the deployment backup.
- Research-evaluation lane can be ignored without changing admission or recommendation authority.

## Evaluation

- Changed: added a zero-authority Fund research lane, truthful Fund health states, canonical price-replay mirror writes, guardian continuity diagnostics, and prerequisite/core-continuity gates for all newly started v2 improvement trials.
- Verified: 23 focused tests, Python/JavaScript syntax, UI contract, deployed hash parity, service health, mirror parity, and a 104-stage production shadow pipeline with 0 failures and 0 required degraded stages.
- Acceptance: production reports formal 0 / research 30, `safety_blocked_research_active`, 0 ranking/overlay/authority leaks, formal consensus 0, and 12 watch-only rows with 0 authority. Guardian reports the safe fallback and the formal-admission bottleneck separately.
- Remaining risk: official PIT universe membership is still unavailable, so formal Fund admission correctly remains at zero. The research lane cannot resolve or bypass that evidence gap.
- Rollback backup: `state/deploy_backups/fund-core-continuity-20260805T084202KST`.
