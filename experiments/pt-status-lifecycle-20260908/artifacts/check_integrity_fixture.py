import contextlib
import io
import json
from pathlib import Path
import sys
from unittest.mock import patch

workspace = Path(__file__).resolve().parents[1]
baseline = '--baseline' in sys.argv
root = workspace / ('artifacts/tmp/baseline' if baseline else 'paper-trader')
sys.path.insert(0, str(root))
from tools.agents import paper_trader_integrity_agent as integrity

def read(path):
    if 'shadow_recommendations' in str(path):
        return {'_read_error': 'synthetic missing artifact'}
    return {'real_trading': False, 'items': [], 'steps': [], 'contract': {'status': 'ok'}}

stream = io.StringIO()
with patch.object(sys, 'argv', ['fixture']), patch.object(integrity, 'read_json', side_effect=read), patch.object(integrity, 'service_status', return_value={'ActiveState': 'active', 'SubState': 'running', 'NRestarts': 0}), patch.object(integrity, 'write_json'), contextlib.redirect_stdout(stream):
    if baseline:
        integrity.main()
    else:
        with patch.object(integrity, 'read_feature_artifact', return_value={'_missing': True}):
            integrity.main()
payload = json.loads(stream.getvalue())
names = [row['name'] for row in payload['problems'] if row['name'].startswith('shadow')]
if baseline:
    assert len(names) == 6, names
else:
    assert not names, names
    assert payload['feature_states']['shadow_recommendations']['status'] == 'not_applicable'
out = {'synthetic': True, 'baseline': baseline, 'canonical_shadow_problem_count': len(names), 'canonical_shadow_problems': names,
       'feature_states': payload.get('feature_states'), 'other_checks_not_operational_evidence': True}
(workspace / ('artifacts/integrity-before.json' if baseline else 'artifacts/integrity-after.json')).write_text(json.dumps(out, ensure_ascii=False, indent=2))
print(json.dumps(out, ensure_ascii=False))
