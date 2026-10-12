"""One-time narrow extraction from the verified deployed source."""
import hashlib,json
from pathlib import Path
W=Path(__file__).resolve().parents[2];R=W/'paper-trader';O=Path(__file__).parent
baseline=json.loads((W/'references/REFACTOR_DEPLOYED_BASELINE_20260909.json').read_text())['files']
assert len(baseline)==298
assert all(hashlib.sha256((R/p).read_bytes()).hexdigest()==h for p,h in baseline.items())
for name in ['scripts/run_research_org_cron.sh','tools/agents/research_pipeline_agent.py']:
    target=O/'baseline'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((R/name).read_bytes())
text=(R/'scripts/run_research_org_cron.sh').read_text()
functions=text[text.index('continuity_evidence_ref()'):text.index('if ! python3 "$PAUSE_GUARD"')]
worker=text[text.index('evidence_before="$(continuity_evidence_ref)"\npython3 "$TASK_STATE" start'):]
worker=worker.replace('timeout "${PIPELINE_TIMEOUT_SECONDS}s" flock -n -E 75 "$LOCK" \\\n  .venv/bin/python', '.venv/bin/python')
worker=worker[:worker.index('if [ "$rc" -eq 75 ]; then')]+worker[worker.index('if [ "$rc" -ne 0 ]; then'):]
header='''#!/usr/bin/env bash
# Private compatibility worker. Only the inherited live manager lease admits it.
set -euo pipefail
cd "$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON=.venv/bin/python
[ -x "$PYTHON" ] || PYTHON=python3
"$PYTHON" -m tools.agents.lib.research_execution --verify-worker || exit $?
STATUS=/tmp/research_pipeline_status.json
LATEST=/tmp/research_pipeline_latest.json
PIPELINE_OUT=/tmp/research_pipeline_cron_${USER:-clawd}.out
PIPELINE_ERR=/tmp/research_pipeline_cron_${USER:-clawd}.err
LOG_PREFIX="$PAPER_TRADER_WRAPPER_STARTED_AT"
STATE_LATEST=state/latest
TASK_STATE=scripts/agent_task_state.py
PIPELINE_TIMEOUT_SECONDS="${PAPER_TRADER_PIPELINE_TIMEOUT_SECONDS:-1800}"
mkdir -p "$STATE_LATEST"

'''
worker=(header+functions+worker).replace('export PAPER_TRADER_WRAPPER_STARTED_AT="$LOG_PREFIX"','export PAPER_TRADER_WRAPPER_STARTED_AT="$LOG_PREFIX"')
(R/'scripts/research_org_worker.sh').write_text(worker)
(R/'scripts/run_research_org_cron.sh').write_text('''#!/usr/bin/env bash
# Compatible cron/manual/Mac remote entry. Arguments and --skip-data-refresh
# defaults live in research_org_worker.sh; ownership lives in research_execution.
set -euo pipefail
cd "$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON=.venv/bin/python
[ -x "$PYTHON" ] || PYTHON=python3
exec "$PYTHON" -m tools.agents.lib.research_execution --wrapper "$@"
''')
p=R/'tools/agents/research_pipeline_agent.py';text=p.read_text()
text=text.replace('def main():\n    ap=', 'def main():\n    from tools.agents.lib.research_execution import pipeline_main\n    return pipeline_main(ROOT, _run_pipeline)\n\n\ndef _run_pipeline():\n    ap=',1)
text=text.replace("report={'run_at':utc_now(),", "report={'batch_execution_id':os.getenv('PT_RESEARCH_EXECUTION_ID'),'run_at':utc_now(),",1)
p.write_text(text)
print('Extracted compatibility worker and guarded direct main; analysis body preserved.')
