# Task Spec: Daily North Star live run

Date: 2026-08-15
Status: Partially complete; dated receipt missing

## Goal

At the 09:20 KST daily run, emit exactly one policy-valid outcome from trusted aggregate state while preserving the single active-action and staged-approval boundaries.

## Context

- Current behavior: one approved local IPS/WAF action is awaiting completion evidence; no project/action decision is open.
- Desired behavior: fail closed if the dated delivery preflight cannot route a valid decision, log the exact bounded reason, and create no authority or replacement work.
- Relevant systems: `finance/north_star_status.json`, its validator, and its contract test.

## Constraints

- Preserve: `economic_freedom` as terminal, capability-only pilot routing, approved action scope, scheduler-owned counters, parked tracks, and the rejected improvement candidate.
- Avoid: external or financial access, new/reopened approvals, raw rows, schedules, credentials, canonical policy changes, and claims of contribution.
- Assumption: an approved action awaiting completion evidence consumes the one-active-action slot.

## Acceptance Criteria

- [x] Structural status validation and the repository contract test pass.
- [x] The 2026-08-15 dated preflight returns exactly one bounded routing diagnostic.
- [ ] Exactly one dated `NO_REPLY` outcome is logged under `state_or_validation_failure` without changing proposals, approvals, counters, candidates, or parked tracks.
- [x] No external action or financial decision occurs.

## Plan

- Validate the aggregate status and dated daily route.
- Record only the bounded fail-closed outcome if the expected diagnostic is exact.
- Re-run structural, contract, and dated checks and compare protected state.

## Verification

- `python3 finance/validate_north_star_status.py`
- `bash finance/test_north_star_status.sh`
- `python3 finance/validate_north_star_status.py --daily-delivery-on 2026-08-15`
- Direct comparison of protected accountability and improvement fields.

## Rollback

- Remove this task spec and the dated daily outcome record; restore only the prior `as_of` value.

## Evaluation

- Changed: added a focused contract regression for the bounded safe-silence path; no dated receipt is present in the current aggregate or as a separate artifact.
- Verified: structural validator and contract test pass, but the 2026-08-15 dated preflight still returns the expected unroutable diagnostic.
- Acceptance: 3/4; receipt persistence and the post-receipt dated preflight remain unverified.
- Remaining risk: the next real scheduled run has not demonstrated receipt persistence; the approved local mapping action still awaits one non-sensitive completion-evidence category.
