# Fund post-mortem pattern review - 2026-06-01

Scope: paper-only artifact analysis for funds that briefly show good returns, then draw down into retirement or liquidation. No broker/order endpoints, trade eligibility, or buy thresholds are changed.

Implemented surface:
- `fund_risk_guardian_agent.py` now emits `post_mortems`, `pattern_summary`, `summary.post_mortem_count`, and `summary.dominant_retirement_pattern` from evaluator, registry, league, and optional trade-history artifacts.
- `org_improvement_guardian_agent.py` reads `/tmp/fund_risk_guardian_latest.json` and proposes controls when repeated early-profit trap, concentration, turnover, or style-mismatch patterns appear.

Intended use: route repeated patterns into allocation caps, validation priority, or retirement/grace-window review. The artifact is not an order signal and should not relax recommendation/buy thresholds.
