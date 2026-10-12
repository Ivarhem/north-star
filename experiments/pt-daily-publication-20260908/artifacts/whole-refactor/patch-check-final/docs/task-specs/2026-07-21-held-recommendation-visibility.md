# Task Spec: Held recommendation visibility

Date: 2026-07-21
Status: Complete

## Goal

Show held recommendation states without weakening approval gates, and prevent stale improvement proposals from appearing pending after their queue is empty.

## Acceptance Criteria

- [x] `research_watch`, `watch`, and `rejected` rows remain visible when approved count is zero.
- [x] The recommendation tab does not block first paint on the multi-megabyte full artifact.
- [x] Static fallback accepts the compact status artifact's `top_items` shape.
- [x] Empty guardian proposal runs clear the prior proposal snapshot.
- [x] UI contract, JavaScript syntax, and focused guardian tests pass locally and in production.

## Safety and Rollback

- Keep trade eligibility and committee/risk gates unchanged; this is display and state-reconciliation only.
- Back up production files before deployment and restore them if verification fails.
- No broker calls, order submission, or strategy threshold changes.

## Evaluation

- Changed: The monitor now consumes the compact recommendation endpoint, normalizes `items`/`top_items`/`recommendations`, and classifies the compact `bucket` field without promoting held rows. The guardian always replaces its proposal snapshot, including with an empty queue.
- Verified: The UI contract, JavaScript syntax, and 21 focused tests passed locally. Production served the new cache token and JS, retained seven backend recommendations, and a guardian run changed the stale proposal snapshot from one proposal/three queued rows to zero/zero.
- Acceptance: Pass.
- Rollback: Restore the four runtime files from `backups/codex-held-visibility-20260721-074211`.
