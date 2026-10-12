#!/usr/bin/env bash
# Compatible cron/manual/Mac remote entry. Arguments and --skip-data-refresh
# defaults live in research_org_worker.sh; ownership lives in research_execution.
set -euo pipefail
cd "$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON=.venv/bin/python
[ -x "$PYTHON" ] || PYTHON=python3
exec "$PYTHON" -m tools.agents.lib.research_execution --wrapper "$@"
