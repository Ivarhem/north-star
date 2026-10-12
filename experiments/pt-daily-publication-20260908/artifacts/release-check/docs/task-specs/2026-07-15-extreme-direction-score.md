# Extreme Direction Shadow Score

Status: Complete

## Goal
Separate likely upward and downward extreme moves in KR recommendations with a signed, auditable shadow score.

## Acceptance
- Deduplicate outcomes by symbol/entry date and use only completed 5D outcomes.
- Label mutually exclusive upward/downward proxy extremes without future fields in features.
- Train on earlier dates and evaluate on later dates with class balancing.
- Emit `-100..100` current-recommendation scores, confidence, feature coverage, and drivers.
- Keep `shadow_only=true`; do not change recommendation, committee, buy, or order gates.
- Publish compact artifacts and a read-only API; pipeline and targeted tests pass.

## Safety / Rollback
- Historical/read-only DB access only; no broker/order path.
- Sparse exact-limit samples force low/degraded confidence rather than threshold changes.
- Roll back by removing the pipeline step/API and score agent; no schema migration is required.

## Evaluation
- PASS: deployed agent, pipeline/config integration, read-only API, and three mirrored artifacts.
- PASS: 8 targeted/safety tests, Python compile, config parsing, and pipeline smoke (`status=ok`, zero compile/config errors).
- PASS: production run scored 10 current recommendations; 0 upward, 2 downward, 8 unclear, range `-34..11`.
- PASS: all outputs retain `shadow_only=true`; no recommendation, committee, buy, sell, or order gate changed.
- Model status is intentionally `degraded` / confidence `low`: later-date validation has 33 samples (4 up, 29 down), AUC 0.5776, balanced accuracy 0.4698, reliability scale 0.388.
- Residual risk: upward validation support is sparse; keep shadow-only and re-evaluate after more labeled outcomes accumulate.
