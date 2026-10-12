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
export KIS_AUTO_STOP_ENABLE_LIVE=false
export KIS_ORDER_PROPOSALS_ENABLED=true
export KIS_ENV=real
export KIS_TR_ID_BALANCE=TTTC8434R
export KIS_MIN_REQUEST_INTERVAL_SECONDS=${KIS_MIN_REQUEST_INTERVAL_SECONDS:-0.5}
export KIS_STOP_ADAPTIVE_INTERVAL=${KIS_STOP_ADAPTIVE_INTERVAL:-true}
exec python3 tools/agents/kis_stop_loss_watcher_agent.py --loop --interval "${KIS_STOP_WATCH_INTERVAL:-5.0}" --confirm-ticks "${KIS_STOP_CONFIRM_TICKS:-1}" --order-type protective_limit
