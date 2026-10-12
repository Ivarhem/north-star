# Task Spec: Daily North Star fail-closed routing check

Date: 2026-08-14
Status: Partially complete; runner integration pending

## Goal

At the 09:20 KST daily run, produce only a policy-valid outcome without reopening an approved decision, exceeding the single active-action boundary, or manufacturing a capability proposal.

## Context

- Current behavior: the structural status validator passes while the approved IPS/WAF mapping action is still awaiting one completion-evidence answer and no project/action decision is open.
- Desired behavior: classify that exact daily-routing state as fail-closed and record one bounded `NO_REPLY` reason.
- Relevant systems: `finance/north_star_status.json`, its validator, and its contract test.

## Constraints

- Preserve: both purpose axes, the parked economic-freedom rollout, approved scope, scheduler-owned counters, and the rejected improvement candidate.
- Avoid: external access, finance rows, new proposals, reopened approvals, legacy open actions, and authority changes.
- Assumptions: a second proposal is not safe while the exact approved action is still in progress under the one-active-action contract.

## Acceptance Criteria

- [x] The ordinary repository status validator and contract test still pass.
- [x] A dated daily-delivery preflight fails with one bounded reason for the current unroutable state.
- [x] No proposal, nudge counter, approval scope, active candidate, or parked track changes.
- [ ] The scheduled runner records a dated `NO_REPLY` under `state_or_validation_failure` without private data.

## Plan

- Add an opt-in daily-delivery preflight to the existing validator and a regression assertion.
- Record the bounded daily outcome in the aggregate status.
- Run structural, contract, and dated daily preflight checks.

## Verification

- `python3 finance/validate_north_star_status.py`
- `bash finance/test_north_star_status.sh`
- `python3 finance/validate_north_star_status.py --daily-delivery-on 2026-08-14`

## Rollback

- Remove the optional daily preflight, its regression assertion, and the two daily `NO_REPLY` fields; restore `as_of` to its prior value if the run record itself must be reverted.

## Evaluation

- Changed: added an opt-in dated daily-delivery preflight and its regression assertion; no dated runner receipt exists yet.
- Verified: structural validator and contract test pass; the dated preflight fails with the expected routing conflict. The 09:20 job exited 1 and did not advance its delivery receipt.
- Acceptance: 3/4; no proposal or authority was created, but runner integration remains unimplemented.
- Remaining risk: the scheduled failure can recur until a Tier 2 runner change handles this safe-silence state; the approved local action still needs a non-sensitive completion-evidence category.
