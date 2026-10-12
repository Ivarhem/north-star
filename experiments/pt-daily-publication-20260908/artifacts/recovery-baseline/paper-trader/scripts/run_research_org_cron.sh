#!/usr/bin/env bash
set -euo pipefail
cd /service/services/paper_trader

STATUS=/tmp/research_pipeline_status.json
LATEST=/tmp/research_pipeline_latest.json
LOCK=/tmp/paper_trader_pipeline_${USER:-clawd}.lock
PIPELINE_OUT=/tmp/research_pipeline_cron_${USER:-clawd}.out
PIPELINE_ERR=/tmp/research_pipeline_cron_${USER:-clawd}.err
LOG_PREFIX="$(date -Is)"
STATE_LATEST=state/latest
TASK_STATE=scripts/agent_task_state.py
PAUSE_GUARD=scripts/batch_pause_guard.py
RUN_MODE="${1:-}"
BACKGROUND_PIPELINE="${PAPER_TRADER_PIPELINE_BACKGROUND:-1}"
PIPELINE_TIMEOUT_SECONDS="${PAPER_TRADER_PIPELINE_TIMEOUT_SECONDS:-1800}"
BACKGROUND_OUT=/tmp/research_pipeline_background_${USER:-clawd}.out
BACKGROUND_ERR=/tmp/research_pipeline_background_${USER:-clawd}.err
if [ "$RUN_MODE" = "--foreground" ]; then
  BACKGROUND_PIPELINE=0
fi
mkdir -p "$STATE_LATEST"

continuity_evidence_ref() {
  python3 - <<'CONTINUITY_REF_PY'
import json
from pathlib import Path
try:
    packet=json.loads(Path('/tmp/context_goal_latest.json').read_text(encoding='utf-8'))
    archive=((packet.get('continuity') or {}).get('evidence_archive') or [])
    ref=next((str(row.get('ref')) for row in archive if isinstance(row,dict) and row.get('retrievable') is True and row.get('ref')), '')
except Exception:
    ref=''
print(ref or '/tmp/research_pipeline_latest.json')
CONTINUITY_REF_PY
}

persist_latest_outputs() {
  mkdir -p "$STATE_LATEST"
  python3 - <<'FREEZE_GUARD_PY'
import json, pathlib, shutil
from datetime import datetime
from zoneinfo import ZoneInfo
root=pathlib.Path('/service/services/paper_trader')
state=root/'state/latest/paper_fund_price_replay_latest.json'
tmp=pathlib.Path('/tmp/paper_fund_price_replay_latest.json')
latest=pathlib.Path('/tmp/research_pipeline_latest.json')
now=datetime.now(ZoneInfo('Asia/Seoul'))
try:
    packet=json.loads(latest.read_text(encoding='utf-8'))
except Exception:
    packet={}
skipped={s.get('agent'):s for s in packet.get('skipped_agents') or [] if isinstance(s,dict)}
freeze='paper_fund_price_replay' in skipped and 'intraday_fund_league_freeze' in str(skipped.get('paper_fund_price_replay',{}).get('reason') or '')
if now.hour < 20 and freeze and state.exists():
    # During the intraday freeze, state/latest is the published D-3Y league.
    # Restore /tmp before cron mirrors latest files so ad-hoc/test replays cannot
    # accidentally become the official fund league snapshot.
    shutil.copy2(state, tmp)
FREEZE_GUARD_PY
  latest_files=(
    /tmp/research_pipeline_status.json
    /tmp/research_pipeline_latest.json
    /tmp/strategy_novelty_pruner_latest.json
    /tmp/recommendation_audit_latest.json
    /tmp/recommendations_latest.json
    /tmp/active_strategy_balancer_latest.json
    /tmp/strategy_candidates_latest.json
    /tmp/paper_fund_price_replay_latest.json
    /tmp/investment_committee_latest.json
    /tmp/stock_research_latest.json
    /tmp/org_improvement_guardian_latest.json
    /tmp/research_experiment_ledger_latest.json
    /tmp/stock_research_near_miss_quarantine_latest.json
    /tmp/stock_research_peer_basket_latest.json
    /tmp/next_trade_issue_context_status.json
    /tmp/next_trade_issue_context_latest.json
    /tmp/agent_task_state_latest.json
  )
  for f in \
    "${latest_files[@]}"; do
    [ -f "$f" ] && cp -f "$f" "$STATE_LATEST/$(basename "$f")" || true
  done
  python3 scripts/sync_latest_artifacts.py "${latest_files[@]}" >/dev/null || true
  return 0
}

if ! python3 "$PAUSE_GUARD" check --task-id paper-trader-research-pipeline --owner cron:research_pipeline --skip-status "$STATUS" >/dev/null; then
  echo "$LOG_PREFIX skip research pipeline: source edit pause active"
  persist_latest_outputs
  exit 0
fi

load=$(cut -d" " -f1 /proc/loadavg)
if awk "BEGIN {exit !($load > 4.0)}"; then
  echo "$LOG_PREFIX skip high load=$load"
  python3 "$TASK_STATE" skip --task-id paper-trader-research-pipeline --owner cron:research_pipeline --kind cron --scope "hourly research pipeline" --summary "skipped high load=$load" >/dev/null || true
  .venv/bin/python scripts/pipeline_status.py --status "$STATUS" --latest "$LATEST" --started-at "$LOG_PREFIX" --returncode 0 --skip-reason "load > 4.0" --mirror /tmp/research_pipeline_status_latest.json --mirror static/research_pipeline_status_latest.json
  persist_latest_outputs
  exit 0
fi

if [ "$BACKGROUND_PIPELINE" = "1" ]; then
  evidence_before="$(continuity_evidence_ref)"
  python3 "$TASK_STATE" start --task-id paper-trader-research-pipeline --owner cron:research_pipeline --kind cron --scope "hourly research pipeline" --files "scripts/run_research_org_cron.sh,tools/agents/research_pipeline_agent.py,configs/research_pipeline.yaml" --checks "research_pipeline_status,paper_trader_contract_check" --expected-metric "required_pipeline_failures" --expected-relation "required_pipeline_failures equals 0 and compact status is ok" --falsifier "any required stage fails or compact status is not ok" --evidence-refs "$evidence_before,/tmp/research_pipeline_status.json" --summary "delegated hourly research pipeline to background worker" >/dev/null || true
  nohup "$0" --foreground >"$BACKGROUND_OUT" 2>"$BACKGROUND_ERR" &
  echo "$LOG_PREFIX delegated research pipeline pid=$!"
  persist_latest_outputs
  exit 0
fi

evidence_before="$(continuity_evidence_ref)"
python3 "$TASK_STATE" start --task-id paper-trader-research-pipeline --owner worker:research_pipeline --kind cron --scope "hourly research pipeline" --files "scripts/run_research_org_cron.sh,tools/agents/research_pipeline_agent.py,configs/research_pipeline.yaml" --checks "research_pipeline_status,paper_trader_contract_check" --expected-metric "required_pipeline_failures" --expected-relation "required_pipeline_failures equals 0 and compact status is ok" --falsifier "any required stage fails or compact status is not ok" --evidence-refs "$evidence_before,/tmp/research_pipeline_status.json" --summary "started hourly research pipeline foreground worker" >/dev/null || true

# Match the service runtime environment for broker-backed read-only data providers.
# These variables enable KIS market context only; trading remains disabled.
set -a
[ -f .env ] && . ./.env || true
[ -f .secrets/kis.env ] && . ./.secrets/kis.env || true
set +a
export KIS_ENABLE_READONLY="${KIS_ENABLE_READONLY:-true}"
export KIS_ENABLE_TRADING="false"

export PAPER_TRADER_WRAPPER_STARTED_AT="$LOG_PREFIX"
set +e
timeout "${PIPELINE_TIMEOUT_SECONDS}s" flock -n -E 75 "$LOCK" \
  .venv/bin/python tools/agents/research_pipeline_agent.py \
  --batch-size 300 \
  --max-batch-size 900 \
  --random-cutoffs 12 \
  --seed 42 \
  --skip-data-refresh \
  > "$PIPELINE_OUT" 2>"$PIPELINE_ERR"
rc=$?
set -e
if [ "$rc" -eq 75 ]; then
  echo "$LOG_PREFIX skip pipeline already running"
  python3 "$TASK_STATE" skip --task-id paper-trader-research-pipeline --owner worker:research_pipeline --kind cron --scope "hourly research pipeline" --summary "skipped: pipeline already running" --returncode "$rc" >/dev/null || true
  .venv/bin/python scripts/pipeline_status.py --status "$STATUS" --latest "$LATEST" --started-at "$LOG_PREFIX" --returncode 0 --skip-reason "pipeline already running" --mirror /tmp/research_pipeline_status_latest.json --mirror static/research_pipeline_status_latest.json
  persist_latest_outputs
  exit 0
fi
if [ "$rc" -ne 0 ]; then
  echo "$LOG_PREFIX pipeline contract issue rc=$rc"
  task_summary="pipeline failed rc=$rc"
  if [ "$rc" -eq 124 ]; then
    task_summary="pipeline timed out after ${PIPELINE_TIMEOUT_SECONDS}s"
  fi
  python3 "$TASK_STATE" fail --task-id paper-trader-research-pipeline --owner worker:research_pipeline --kind cron --scope "hourly research pipeline" --summary "$task_summary" --detail "$(tail -c 2000 "$PIPELINE_ERR" 2>/dev/null || true)" --returncode "$rc" >/dev/null || true
  cat "$PIPELINE_ERR" || true
  .venv/bin/python scripts/pipeline_status.py --status "$STATUS" --latest "$LATEST" --started-at "$LOG_PREFIX" --returncode "$rc" --error-file "$PIPELINE_ERR" --mirror /tmp/research_pipeline_status_latest.json --mirror static/research_pipeline_status_latest.json
  persist_latest_outputs
  exit $rc
fi

.venv/bin/python scripts/pipeline_status.py --status "$STATUS" --latest "$LATEST" --started-at "$LOG_PREFIX" --returncode "$rc" --error-file "$PIPELINE_ERR" --mirror /tmp/research_pipeline_status_latest.json --mirror static/research_pipeline_status_latest.json

pipeline_task_status=$(python3 - <<PY
import json, pathlib
try:
    print(json.loads(pathlib.Path("$STATUS").read_text()).get("status") or "unknown")
except Exception:
    print("unknown")
PY
)
evidence_after="$(continuity_evidence_ref)"
if [ "$pipeline_task_status" = "ok" ]; then
  python3 "$TASK_STATE" complete --task-id paper-trader-research-pipeline --owner worker:research_pipeline --kind cron --scope "hourly research pipeline" --summary "pipeline verification completed with compact status ok" --comparison "matched" --evidence-refs "$evidence_after,/tmp/research_pipeline_status.json" --returncode "$rc" >/dev/null || true
else
  python3 "$TASK_STATE" fail --task-id paper-trader-research-pipeline --owner worker:research_pipeline --kind cron --scope "hourly research pipeline" --summary "pipeline verification needs attention: $pipeline_task_status" --comparison "contradicted" --evidence-refs "$evidence_after,/tmp/research_pipeline_status.json" --returncode "$rc" >/dev/null || true
fi
persist_latest_outputs
