# Task Spec: KRX secret activation and one-day smoke

Date: 2026-08-11
Status: Complete

## Goal

Register the user-provided KRX OPEN API token as a production secret and prove one exact missing replay date can be ingested without weakening paper-only gates.

## Acceptance

- [x] Local token and server `.env`/backup permissions are `0600`.
- [x] Token travels only through stdin/SSH and is absent from commands, stdout, logs, manifests, and artifacts.
- [x] Existing server `.env` is backed up before an atomic update.
- [x] Exactly one required missing date is fetched from both official KOSPI/KOSDAQ endpoints. Initial HTTP 401 later became HTTP 200 from both Mac and Ubuntu after approval propagation.
- [x] Schema/date/count/hash/manifest verification passes; coverage advances by exactly one and conflicts remain zero.
- [x] Fund admission and order boundaries remain locked/paper-only; no bulk backfill runs.
- [x] On any provider or validation failure, restore `.env`, keep admission locked, and stop.

## Prediction and falsifier

Prediction: the key is accepted for both markets and coverage moves from 0/728 to 1/728. Falsifier: 401/403, malformed/partial response, secret leakage, coverage delta other than one, any conflict, gate relaxation, or order activity.

## Rollback

Atomically restore the isolated `0600` `.env` backup, remove only transient staging material, retain evidence/database rows only if the full validation transaction succeeded, and leave Fund admission locked.

## Evaluation

- Changed: Secured and activated the secret; accepted official alphanumeric six-character KRX short codes; repaired stale SQLite WAL/SHM write permissions; retained bounded hourly ingestion.
- Verified: Both endpoints returned HTTP 200 from Mac and Ubuntu. Date 2023-08-10 stored 2,616 members from two immutable `0440` raw files and one manifest; coverage advanced exactly 0→1/728 with zero conflicts. Fifteen tests pass locally/production; 11,569 output/log/evidence files and 550 readable process environments contained zero token matches; order boundary passed and real trading remained false.
- Acceptance: Pass. The initial HTTP 401 and read-only DB failures both rolled back or failed closed without coverage, conflict, admission, or order side effects before the successful retry.
- Remaining risk: 727 historical dates remain. The hourly pipeline will ingest two dates per run; Fund admission stays degraded until full coverage and canonical D-3Y replay gates pass.
