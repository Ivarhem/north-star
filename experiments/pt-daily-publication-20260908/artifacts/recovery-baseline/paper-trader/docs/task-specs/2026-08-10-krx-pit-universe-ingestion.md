# Task Spec: Official KRX PIT universe ingestion

Date: 2026-08-10
Status: Implemented · External Credential Pending

## Goal

Create the missing official-data path that can fill Fund D-3Y point-in-time universe coverage without scraping, weakening admission gates, or granting order authority.

## Current evidence

- Fund admission is fresh but 0/30; all are `blocked_source_integrity`.
- Canonical replay execution integrity passes, while authoritative PIT coverage is 0/730.
- KRX OPEN API officially offers KOSPI/KOSDAQ daily stock data since 2010 but requires an approved `AUTH_KEY`.
- The server has no KRX credential; the existing provenance stage only reports status and has no downloader/import caller.

## Constraints

- Official KRX OPEN API or user-supplied official export only; no Data Marketplace scraping or login/approval bypass.
- Secrets stay in headers/env and never enter logs, evidence, manifests, or artifacts.
- Append-only raw evidence and provenance; conflicts fail closed.
- Coverage completion never equals Fund admission by itself; replay, critic, regime, risk, committee, and lifecycle gates remain intact.
- No real orders or broker/exchange write calls.

## Acceptance

- [x] Missing replay dates are derived from the same KR daily-price calendar used by replay.
- [x] Agent distinguishes `blocked_configuration`, provider/rate failure, partial progress, and complete coverage.
- [x] Official API responses are timeout-bounded, rate-capped, schema/date/count validated, normalized deterministically, and stored with SHA-256 evidence.
- [x] Manual imports require the same immutable raw evidence and an explicit provenance manifest.
- [x] Authoritative snapshots cannot be recorded without validated raw evidence.
- [x] Pipeline schedules only a bounded incremental batch before provenance/replay and does not block unrelated research.
- [x] Full heavy replay/admission is triggered only after exact required-date coverage with zero conflicts.
- [x] Tests cover missing key, tampering, malformed symbols/date mismatch, duplicates/conflicts, mocked progress, complete coverage, and unchanged paper-only gates.
- [x] Production deployment preserves current DB/artifacts and reports the external credential blocker truthfully.

## Pre-change prediction and falsifier

- Prediction: without a KRX key, the new stage exits safely as `blocked_configuration`, coverage remains 0/730, and the rest of the pipeline continues. With mocked official responses, validated evidence advances exact-date coverage and never leaks the key.
- Falsifier: any scrape fallback occurs, a key appears in output/evidence, unsigned/tampered evidence becomes authoritative, partial coverage unlocks admission, or the pipeline fails because credentials are absent.

## Plan

1. Harden provenance evidence validation.
2. Add an official API/manual-export ingestion agent with bounded batches.
3. Wire status and promotion-safe scheduling into the pipeline.
4. Test locally, deploy narrowly with backup, and run a configuration-state smoke test only.

## Rollback

Remove the new stage/agent and restore the scoped provenance/pipeline/config files. Keep the append-only database and evidence directory untouched for audit; no schema-destructive rollback.

## Evaluation

- Changed: Added official KRX API/manual-export ingestion, immutable evidence verification, exact-date pipeline gating, Fund status propagation, and UI progress copy.
- Verified: 15 unit tests pass locally and on production; Python/JS/YAML/static UI/order-boundary checks pass locally; production missing-key smoke returned `blocked_configuration`, 0/728 coverage, zero conflicts, and no orders.
- Acceptance: All implementation and fail-closed acceptance checks pass. Live provider ingestion remains intentionally unexecuted without approved credentials.
- Remaining blocker: Obtain KRX OPEN API approval/key and register `KRX_OPENAPI_AUTH_KEY`; then the bounded two-date batches can begin and eventually trigger one canonical D-3Y replay.
