"""Schema-valid synthetic UI inputs, processed by the real evidence producer. Offline only."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
from test_investment_evidence import sample_inputs, AT
from tools.agents.lib.investment_evidence import run, read_view

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, default=ROOT.parent / 'artifacts/ui-fixture')
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
inputs = sample_inputs()
long_name = '합성 반도체 공급망 재편과 장기 투자 확대에 따른 수익성 검증이 필요한 기업'
inputs['recommendations']['items'][0]['name'] = long_name
other = copy.deepcopy(inputs['recommendations']['items'][0])
other.update(symbol='SYNTH-LONG.CLASS-A', market='US', name=long_name + ' 미국',
             recommendation_history_id=43, analysis_price=123456789.123456,
             analysis_price_date='2026-09-08T11:00:00+00:00')
other['technical_risk_context'].update(cmf20=-0.123456, mfi14=89.125)
inputs['recommendations']['items'].append(other)
for key in ('issues','news'):
    row = inputs[key]['issues'][0]
    row['label'] += ' · ' + long_name + '의 수요 둔화 가능성과 반대 관측'
    row['sources'].append(dict(row['sources'][0], source_id='synthetic-news-2',
        title='합성 장기 수요 자료 · 직접적인 상승 원인으로 확인되지 않은 다른 발표',
        url='https://example.invalid/synthetic/' + 'long-source-reference-' * 12,
        published_at='2026-09-08T09:31:02.123456+00:00'))
    row['mentioned_symbols'] = ['005930.KS', other['symbol']]
    if key == 'issues': row['affected_symbols'] = row['mentioned_symbols']
inputs['gainers']['items'][1].update(symbol=other['symbol'], name=long_name + ' 미국', price=123456789.123456)
with tempfile.TemporaryDirectory(dir=args.output) as folder:
    db = Path(folder) / 'synthetic.sqlite3'
    receipt = run(db, lambda: inputs, AT)
    assert 'snapshot_id' in receipt, receipt
    view = read_view(db, at=AT)
    if view['snapshot'] is None:
        view = read_view(db, at=AT, snapshot_id=receipt['snapshot_id'])
assert receipt['metrics']['model_calls'] == 0
counts = {scope:sum(r['scope'] == scope for r in view['snapshot']['records']) for scope in ('recommendations','issues','gainers')}
assert all(count >= 2 for count in counts.values()), counts
for record in view['snapshot']['records']:
    assert record['opposing_evidence'] and record['reconsideration']
outcomes = {'items': [dict(symbol=('005930.KS' if i % 2 == 0 else other['symbol']), name=long_name,
    trade_date='2026-09-08', run_at='2026-09-08T01:00:00+00:00', status='complete', event='stop_hit' if i % 2 else 'target_hit',
    entry_close=123456789.123456, event_price=123456700.123456,
    forward_return_pct=-12.3456 if i % 2 else 15.6789, excess_return_pct=-15.2345,
    hit=i % 2 == 0, market='KR' if i % 2 == 0 else 'US') for i in range(10)], 'summary': {}}
payloads = {'view.json':view, 'recommendations.json':inputs['recommendations'], 'outcomes.json':outcomes,
            'inputs.json':inputs, 'worker.json':{'status':'unknown','worker':{'last_run_at':AT,'cadence_recommendation':'3m'}}}
hashes = {}
for name, payload in payloads.items():
    raw = json.dumps(payload, ensure_ascii=False, indent=2).encode()
    (args.output / name).write_bytes(raw)
    hashes[name] = hashlib.sha256(raw).hexdigest()
(args.output / 'manifest.json').write_text(json.dumps({'synthetic_only':True,'as_of':AT,'counts':counts,
    'files':hashes,'model_calls':0,'external_calls':0,'producer_receipt':receipt},ensure_ascii=False,indent=2))
print(json.dumps({'synthetic_only':True,'counts':counts,'model_calls':0}))
