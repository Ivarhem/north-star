#!/usr/bin/env bash
set -euo pipefail
cd /service/services/paper_trader
if [[ -f .secrets/kis.env ]]; then
  set -a
  # shellcheck disable=SC1091
  . .secrets/kis.env
  set +a
fi
export KIS_ENABLE_READONLY=true
export KIS_ENABLE_TRADING=false
export KIS_ENV=real
export KIS_MIN_REQUEST_INTERVAL_SECONDS=${KIS_MIN_REQUEST_INTERVAL_SECONDS:-0.5}
# market-hours guard: weekdays 09:00-15:20 KST only
hm=$(TZ=Asia/Seoul date +%H%M)
dow=$(TZ=Asia/Seoul date +%u)
if [[ "$dow" -gt 5 || "$hm" < "0900" || "$hm" > "1520" ]]; then
  python3 tools/agents/recommendation_intraday_monitor_agent.py --no-fetch --limit "${RECOMMENDATION_INTRADAY_LIMIT:-20}" --keep-days "${RECOMMENDATION_INTRADAY_KEEP_DAYS:-7}"
  exit 0
fi
exec python3 tools/agents/recommendation_intraday_monitor_agent.py --limit "${RECOMMENDATION_INTRADAY_LIMIT:-20}" --keep-days "${RECOMMENDATION_INTRADAY_KEEP_DAYS:-7}"
