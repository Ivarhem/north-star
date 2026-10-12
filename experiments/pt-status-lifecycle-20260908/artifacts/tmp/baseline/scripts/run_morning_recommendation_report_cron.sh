#!/usr/bin/env bash
set -euo pipefail

cd /service/services/paper_trader

set -a
[ -f .env ] && . ./.env || true
[ -f .secrets/kis.env ] && . ./.secrets/kis.env || true
set +a

export KIS_ENABLE_READONLY="${KIS_ENABLE_READONLY:-true}"
export KIS_ENABLE_TRADING="false"

umask 077
capacity_error="/tmp/kis_account_capacity_cron_latest.err"
if ! timeout 30s .venv/bin/python tools/agents/kis_account_capacity_agent.py >/dev/null 2>"$capacity_error"; then
  printf '%s %s\n' "$(date -Is)" "capacity refresh failed or timed out; morning report continues" >>"$capacity_error"
else
  : >"$capacity_error"
fi
chmod 600 "$capacity_error"

python3 tools/agents/morning_recommendation_report_agent.py
