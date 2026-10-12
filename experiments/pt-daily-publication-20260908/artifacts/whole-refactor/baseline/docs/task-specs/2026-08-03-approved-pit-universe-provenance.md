# Approved point-in-time fund universe provenance

Status: Complete

## Goal

Implement the approved, authoritative point-in-time universe provenance path so fund replays can eventually use membership known on each replay date without look-ahead bias.

## Approval scope

- User approved implementation on 2026-08-03.
- Approval covers append-only storage, official-source ingestion, replay wiring, monitoring, tests, and deployment.
- Approval does not authorize fabricated/current-only history, relaxed fund admission or recommendation gates, or real orders.

## Acceptance

- Official dated snapshots are validated, content-hashed, append-only, and idempotent.
- Empty, future-dated, tampered, non-authoritative, or incomplete coverage fails closed.
- Current common-universe observations are recorded as non-authoritative and can never unlock historical replay.
- Replay filters each day by the exact validated snapshot for that date only when complete coverage exists.
- With no official historical rows available, all fund recommendation/admission authority remains blocked and the artifact explains why.
- Focused tests, order-boundary checks, production pipeline, and service health pass.

## Safety / rollback

- Paper-only; no broker/order path changes.
- Back up deployed files and state before production changes.
- Roll back scoped code and preserve the append-only database for audit if verification regresses.

## Result

- Implemented and deployed append-only snapshot validation, official-source import, current-observation separation, exact-date coverage, conflict detection, and replay/admission integration.
- Production clean post-deploy pipeline: `ok`, 104 stages, 0 failed, 0 required degraded.
- Production D-3Y replay: 30 funds / 727 trading dates, execution integrity passed, recommendation authority remained false.
- Production admission: 0 admitted; all 30 remain `blocked_source_integrity` because official PIT coverage is 0/728.
- Guardian: 0 approval-required, 0 awaiting user approval, 0 PIT patch proposals; remaining state is `await_authoritative_fund_universe_ingestion`.
- Service: active and `/health` returned `ok`.
- Backup: `backups/codex-pit-universe-provenance-20260803T2348KST`.
