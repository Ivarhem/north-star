#!/usr/bin/env bash
set -euo pipefail

cd /service/services/paper_trader

set -a
[ -f .env ] && . ./.env || true
[ -f .secrets/kis.env ] && . ./.secrets/kis.env || true
set +a

umask 077
.venv/bin/python tools/agents/recommendation_outcome_tracker_agent.py --limit 500 > /tmp/aftermarket_review_cron.out 2> /tmp/aftermarket_review_cron.err

python3 - <<'PYSYNC'
import json
import shutil
from pathlib import Path

ROOT = Path('/service/services/paper_trader')
latest = Path('/tmp/recommendation_aftermarket_review_latest.json')
ready = Path('/tmp/recommendation_aftermarket_review_last_ready.json')
for dest in [ROOT / 'state/latest/recommendation_aftermarket_review_latest.json', ROOT / 'static/recommendation_aftermarket_review_latest.json']:
    if latest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(latest, dest)
if ready.exists():
    for dest in [ROOT / 'state/latest/recommendation_aftermarket_review_last_ready.json', ROOT / 'static/recommendation_aftermarket_review_last_ready.json']:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ready, dest)
packet = json.loads(latest.read_text(encoding='utf-8')) if latest.exists() else {"ready": False}
print(json.dumps({'status': 'ok' if packet.get('ready') else 'not_ready', 'source': str(latest) if latest.exists() else None}, ensure_ascii=False))
PYSYNC

# Independent evidence stage: failure cannot invalidate the completed outcome review.
# Reads compact persisted research inputs only; repeated daily inputs are no-ops.
if ! .venv/bin/python tools/agents/investment_evidence_agent.py; then
    echo 'investment evidence unavailable/partial; existing performance review preserved' >&2
fi
