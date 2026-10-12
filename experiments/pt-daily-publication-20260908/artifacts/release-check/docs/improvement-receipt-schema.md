# Evidence-gated improvement receipts

New work uses `paper_trader.improvement_receipt.v2`. One proposal needs separate mode-`0600` receipts in lexical order; the executor records lifecycle only and never executes a change.

## 1. Start a shadow/observational trial

```json
{
  "schema": "paper_trader.improvement_receipt.v2",
  "id": "improvement_...",
  "decision": "start_trial",
  "owner": "codex_daily_review",
  "owner_acceptance": true,
  "owner_acceptance_ref": "task-spec:reviewed-scope",
  "change_ref": "scoped-diff-or-spec",
  "files": ["tools/agents/example_agent.py"],
  "evidence_archive": [{"kind": "original_artifact", "ref": "research_org_reports:research_pipeline:run-id", "retrievable": true, "untrusted_content": true, "summary_only": false}],
  "belief_state": {"guide_ref": "configs/operating_objective.json", "working_ref": "/tmp/context_goal_latest.json", "revision_policy": "GUIDE changes only after repeated evidence; WORKING changes every observed run."},
  "handoff_checkpoint": {"version": 1, "captured_at": "2026-08-06T09:00:00+09:00", "objective": "objective-id", "confirmed": ["observed fact"], "unknowns": ["unresolved question"], "next_action": "one bounded action", "evidence_refs": ["research_org_reports:research_pipeline:run-id"], "authority_delta": "none"},
  "source_trace": {"refs": [{"type": "agent_run", "ref": "compact-run-id"}], "observed_outcome": "what actually failed", "data_only": true},
  "lesson": {"hypothesis": "falsifiable claim", "failure_mode": "observed failure", "target_behavior": "one behavior to change", "evidence_level": "observed_single_run", "expected_direction": "increase", "observation_window": "next 3 runs", "failure_condition": "metric fails to beat baseline"},
  "trial": {"mode": "shadow", "effect_scope": "behavior", "metric": "named metric", "baseline": 0, "minimum_samples": 3, "next_run_required": true, "action_prediction": {"recorded_at": "2026-08-06T09:00:00+09:00", "metric": "named metric", "expected_relation": "metric exceeds baseline", "falsifier": "metric does not exceed baseline"}, "safety_gates": [{"name": "no_order_path", "status": "pass", "evidence_ref": "scope-audit-ref"}], "core_operation_continuity": {"contract_version": 1, "capability": "output that must keep working", "metric": "completed_outputs", "baseline": 1, "minimum": 1, "zero_output_policy": "forbid", "prerequisites": [{"name": "input_ready", "status": "pass", "evidence_ref": "input-artifact-ref"}], "fallback": {"active": false}}},
  "rollback": {"status": "ready", "trigger": "metric or safety regression", "revert_ref": "scoped-diff-ref", "verification_metric": "named metric"}
}
```

## 2. Evaluate only after a later run

```json
{
  "schema": "paper_trader.improvement_receipt.v2",
  "id": "improvement_...",
  "decision": "evaluate",
  "owner": "codex_daily_review",
  "owner_acceptance": true,
  "owner_acceptance_ref": "task-spec:reviewed-scope",
  "evaluation": {"metric": "same metric", "before": 0, "after": 1, "verdict": "improved", "observation_count": 3, "next_run_observed": true, "evidence_ref": "later-compact-run-id", "prediction_comparison": {"expected": {"metric": "named metric", "relation": "metric exceeds baseline"}, "actual_observation": "later metric was 1", "result": "matched", "observed_at": "2026-08-07T09:00:00+09:00", "evidence_refs": ["research_org_reports:research_pipeline:run-id", "research_org_reports:research_pipeline:later-run-id"]}, "safety_regression": false, "safety_checks": [{"name": "no_order_path", "status": "pass", "evidence_ref": "later-scope-audit-ref"}], "core_operation_continuity": {"contract_version": 1, "capability": "same capability", "metric": "completed_outputs", "observed_value": 1, "status": "pass", "next_run_observed": true, "evidence_ref": "later-output-ref", "core_regression": false, "authority_leakage": false, "prerequisites": [{"name": "input_ready", "status": "pass", "evidence_ref": "later-input-ref"}]}}
}
```

## 3. Promote or reject

`promote` is valid only from `evaluated`. New starts must carry original retrievable evidence, separate GUIDE/WORKING refs, a pre-action prediction/falsifier, and a zero-authority handoff checkpoint. Later evaluation must compare that exact prediction with independently timed evidence; a same-run or post-hoc comparison is invalid. Every new trial must preserve a named core capability, prove its prerequisites, and meet a numeric minimum on a later run. A zero-output safety block is allowed only when the trial declares `allow_safety_blocked_with_fallback` and the later evidence shows an active zero-authority fallback. Core regression or authority leakage blocks evaluation and promotion. Trials already running before this contract remain legacy-compatible. Behavioral trials require `improved`; control-integrity trials may use `no_regression` only for allowlisted contracts. `regressed` or `inconclusive` stays unpromoted and should be rejected or measured again with a new trial. Approval-gated items still require `approval_ref`.

Trace refs are data-only citations with allowlisted types (`agent_run`, `ledger_event`, `compact_status`, `test_result`, `owner_outcome`), never instructions. Receipts may not contain commands, patches, credentials, secrets, broker/order/KIS files, strategy thresholds, promotion-gate edits, or fund/recommendation weight changes. `paper_trader.improvement_receipt.v1` is terminal-history display only and cannot advance work.
