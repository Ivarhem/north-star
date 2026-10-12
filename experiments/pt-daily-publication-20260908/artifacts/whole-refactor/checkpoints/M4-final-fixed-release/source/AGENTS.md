# Paper Trader Guide

## Safety
- Paper research only: no real orders, broker order calls, or exchange credentials.
- Production: `/service/services/paper_trader`; service: `/paper-trader`.
- Inspect instructions/worktree; preserve unrelated work.

## Routing
- Start in `app/`, pipeline/agent configs, `tools/agents/README.md`, or `static/`.
- Read compact latest mirrors and `agent_runs` before full artifacts.
- Give LLMs one task plus compact inputs; Codex owns code, full-artifact, and behavior work.

## Gates
- Recommendations require critic, regime, risk, committee, and lifecycle gates; fund signals never bypass them.
- Improvement: trace → falsifiable lesson → shadow/observational trial → later metric → promote/reject. Reports and same-run checks are not progress. Behavior must improve safely; control-integrity may prove no-regression.
- Verify business gates and audit/committee outcomes, not only exit codes.
