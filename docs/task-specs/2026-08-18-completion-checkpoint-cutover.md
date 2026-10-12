# North Star Checkpoint Cutover

Date: 2026-08-18
Status: Applied; evidence pending

## Goal
Replace blocked `NO_REPLY` with one evidence choice; keep one weekly path.

## Metrics
- Baseline: actionable checkpoint 0; weekly paths 2.
- Target: one `1/2/3/4` attempt; one weekly path.
- Falsifier: repeat, authority mutation, external send, or legacy run.

## Scope
- Change status, validator/tests, and Daily policy.
- Preserve approval, receipts, TOMLs, plist, and boundaries.
- Ban customer access, Telegram, new automation, and legacy edits.

## Acceptance
- [x] Structure, route, North Star, and 82 bridge tests pass.
- [x] Ambiguous input is no-op; exact input resolves without authority.
- [x] 0600 backup; legacy disabled/unloaded; Desktop ACTIVE/local.
- [ ] Next Daily shows one checkpoint; 8/24 shows one weekly path.

## Rollback
Restore backups; `launchctl enable` then `bootstrap`.

## Evaluation
- Protected state matches outside allowed fields.
- Adoption waits for both later runs.
