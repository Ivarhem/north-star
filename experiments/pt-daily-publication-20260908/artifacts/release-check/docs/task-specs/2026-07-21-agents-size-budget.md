# Task Spec: AGENTS size budget

Date: 2026-07-21
Status: Complete

## Goal

Bring the paper-trader `AGENTS.md` below the 1,000-byte compression threshold and synchronize the exact file to production without weakening safety or verification rules.

## Acceptance Criteria

- [x] Local and production project `AGENTS.md` are below 1,000 bytes.
- [x] Paper-only, production routing, generated-data, gate, and verification rules remain present.
- [x] Local and production SHA-256 hashes match.

## Safety and Rollback

- Back up the production file before replacement.
- Change no runtime code, service, schedule, strategy, or trading behavior.

## Evaluation

- Changed: Compressed the project guide from 1,070 bytes locally and 3,069 bytes in production to one 994-byte canonical file.
- Verified: Local and production sizes are 994 bytes and SHA-256 hashes both equal `ecbc9af81d4bcc97076386feb77c921f385dd129dc1d90ae161b5ca9b674c0c1`.
- Acceptance: Pass.
- Rollback: Restore `backups/codex-agents-size-20260721-082428/AGENTS.md` in production.
