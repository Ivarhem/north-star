#!/usr/bin/env bash
set -euo pipefail
cd /service/services/paper_trader
LOG=logs/ray_ops_loop_cron.log
LOCK=/tmp/ray_ops_loop_${USER:-clawd}.lock
STATE_LATEST=state/latest
mkdir -p logs "$STATE_LATEST"
{
  echo "$(date -Is) start ray_ops_loop"
  set +e
  flock -n -E 75 "$LOCK" .venv/bin/python tools/agents/ray_ops_loop_agent.py
  rc=$?
  set -e
  echo "$(date -Is) done ray_ops_loop rc=$rc"
  [ -f /tmp/ray_ops_review_latest.json ] && cp -f /tmp/ray_ops_review_latest.json "$STATE_LATEST/ray_ops_review_latest.json" || true
  [ -f /tmp/ray_ops_review_queue_latest.json ] && cp -f /tmp/ray_ops_review_queue_latest.json "$STATE_LATEST/ray_ops_review_queue_latest.json" || true
  python3 scripts/sync_latest_artifacts.py /tmp/ray_ops_review_latest.json /tmp/ray_ops_review_queue_latest.json >/dev/null || true
  exit "$rc"
} >>"$LOG" 2>&1
