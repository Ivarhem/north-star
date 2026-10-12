"""Generate review artifacts using synthetic public-shaped inputs only."""
import json
from pathlib import Path
import sys

workspace = Path(__file__).resolve().parents[1]
root = workspace / 'paper-trader'
sys.path[:0] = [str(root), str(root / 'tests')]
from test_status_lifecycle import report_fixture, shadow_fixture, AT, FAIL
from test_investment_evidence import sample_inputs, AT as EVIDENCE_AT
from tools.agents.lib import investment_evidence as e
from tools.agents.lib.pipeline_state import build_pipeline_state, queue_state
from tools.agents.lib.feature_state import feature_view
from tools.agents.lib.stage_manifest import load_pipeline_config

smoke = workspace / 'artifacts/smoke'
smoke.mkdir(exist_ok=True)
store = smoke / 'synthetic.sqlite3'
if store.exists():
    store.unlink()
e.run(store, sample_inputs, EVIDENCE_AT)
(smoke / 'view.json').write_text(json.dumps(e.read_view(store, at=EVIDENCE_AT), ensure_ascii=False, indent=2))
report = report_fixture()
failed = build_pipeline_state(report, {'last_ok_at': AT, 'last_fail_at': FAIL})
cases = {
    'different_attempts': failed,
    'confirmed_zero': build_pipeline_state(report),
    'unknown': build_pipeline_state({}),
    'old_disabled_artifact': feature_view(load_pipeline_config(), 'shadow_recommendations', shadow_fixture()),
    'no_aggregation': queue_state({}, []),
    'queue_zero': queue_state({'status': 'ok', 'action_queue': [], 'patch_proposals': [], 'approval_required': [], 'classified_findings': []}, []),
}
(workspace / 'artifacts/after.json').write_text(json.dumps(cases, ensure_ascii=False, indent=2))
source = (root / 'static/monitor.js').read_text()
functions = source[source.index('function lifecycleStateText('):source.index('const monitorFetchers')]
ids = ['org-brief-headline','org-axis-status','org-priority-findings','org-watch-findings','org-domain-summary']
sections = []
for i, key in enumerate(['unknown', 'confirmed_zero', 'different_attempts']):
    sections.append(f'<section><h2>{key} · synthetic</h2>' + ''.join(f'<div id="case{i}-{id}"></div>' for id in ids) + '</section>')
html = '''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>상태 수명주기 합성 검토</title><style>body{font:16px system-ui;background:#111827;color:#f8fafc;margin:24px}section{border:1px solid #64748b;padding:16px;margin:16px 0;overflow-wrap:anywhere}h2{font-size:20px}.empty-state{padding:12px;color:#e2e8f0}</style>
<h1>합성 fixture · 운영 자료 아님</h1>''' + ''.join(sections) + '<script>\n' + functions + '\n'
html += 'const cases=' + json.dumps(cases, ensure_ascii=False).replace('<', '\\u003c') + ';\n'
html += '''let prefix='';
function escapeHtml(v){return String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');}
function setHtml(id,value){document.getElementById(prefix+id).innerHTML=value;}
function pct(v){return String(v);}
['unknown','confirmed_zero','different_attempts'].forEach((key,i)=>{prefix='case'+i+'-';renderOrgBrief({state_model:cases[key],queue_state:cases[key==='confirmed_zero'?'queue_zero':'no_aggregation']});});
document.body.dataset.fixtureRendered='true';
</script></html>'''
(workspace / 'artifacts/browser-harness.html').write_text(html)
print('Synthetic evidence DOM, state and browser fixtures generated')
