# Polestar one-shot release

Status: approved release, exact proposal approval pending.

Objective: exit the hold and surface one fresh proposal without pre-approving unknown scope.

Baseline: active/pending/executing 0; hold `9EFC861F` expired 2026-08-31 14:00 KST; runner healthy and silent.

Decision: CAS-clear the matching hold, arm one-shot delivery cap 1, and trigger one hourly run. Do not create execution authority, approve, access finance data, or change cadence/capacity.

Prediction: one fingerprint-bound proposal is delivered once, then waits for an exact code. Falsifier: no proposal, duplicate delivery, mismatch, or execution.

Verification: validator, revision/readback, launch result, Telegram receipt. Later evidence: exact decision and bounded outcome.

Rollback: before delivery, CAS-restore the hold and remove the release; after delivery, preserve receipt and reject/expire the proposal normally.
