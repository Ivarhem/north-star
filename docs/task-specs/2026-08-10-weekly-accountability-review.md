# Task Spec: Weekly accountability review

Date: 2026-08-10
Status: Complete

## Goal

Produce one evidence-backed weekly North Star accountability review and apply only non-critical, local, reversible state-consistency fixes that are directly supported by existing aggregate evidence.

## Context

- Current behavior: cash-flow classification is closed by an owner-authorized estimate; repeatable non-labor income is the selected evidence direction, but no candidate or validation path is verified.
- Desired behavior: report the real bottleneck, age and countermetrics, close the hindsight loop explicitly, and keep at most one eligible sub-10-minute action open under the existing policy.
- Relevant systems: `finance/north_star_status.json`, `finance/WORKING.md`, `finance/NEXT_ACTION.md`, aggregate weekly evidence, and the local status validator.

## Constraints

- Preserve: mission, directional aspiration, aggregate-only privacy, owner decision authority, parked tracks, dated deferrals, nudge counters, and one-action maximum.
- Avoid: raw finance rows, external finance access, outreach, orders, credentials, schedules, deployment, destructive changes, unverified financial claims, and counting notes or same-run checks as improvement.
- Assumptions: 2026-08-10 KST is the review date; only evidence already present in the workspace may support state changes.

## Acceptance Criteria

- [x] Review reports completed and missed/deferred/declined actions, verified metric delta, planned-realized gap, nudge count/cap, and exactly one commitment if an action is open.
- [x] Hindsight candidate reports trace, falsifiable lesson, trial/sample-path state, absolute deadline, later observation, metric delta, and a promote/reject/inconclusive-close decision.
- [x] Any edit is local, reversible, aggregate-only, policy-valid, and does not alter canonical recommendation or risk authority.
- [x] Local validation passes after edits; a validation/tool failure is reported.

## Plan

- Inspect current aggregate notes and verified outcomes for the review window.
- Run the fail-closed status validator and identify only evidence-backed consistency gaps.
- Apply the smallest authorized local fix, if any, then re-run narrow validation.
- Evaluate each acceptance criterion and issue one concise Korean review.

## Verification

- `python3 finance/validate_north_star_status.py finance/north_star_status.json`
- `bash finance/test_north_star_status.sh`
- Direct inspection of changed aggregate-only files.

## Rollback

- Revert only the exact hunks introduced by this review; no external or irreversible state is touched.

## Evaluation

- Changed: added fail-closed future-checkpoint validation and regression cases; corrected the status and WORKING checkpoint from an impossible future time to their observed local write time. No financial metric, objective, recommendation authority, action counter, or external state changed.
- Verified: `python3 finance/validate_north_star_status.py finance/north_star_status.json`, `bash finance/test_north_star_status.sh`, and Python bytecode compilation all pass.
- Acceptance: all criteria pass. The control edit is not counted as a North Star improvement until a later run observes it.
- Remaining risk: the repeatable-income candidate and validation path remain unselected, the recurring-income metric remains unverified, and the current canonical objective still describes the completed cash-flow classification.
