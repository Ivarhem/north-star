"""First daily candidate cohort and subsequent price observations, never promotions."""
import json
import sqlite3
from contextlib import closing
from .domain import canonical, identity
from . import analysis_store, paper_store, publication, query
from .observation_model import make_decisions, calculate


def initialize(path):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS selection_cohorts(day TEXT PRIMARY KEY,candidate_id TEXT NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS selection_observations(id TEXT PRIMARY KEY,day TEXT NOT NULL,decision TEXT NOT NULL,metadata TEXT NOT NULL,result TEXT)')


def advance(a, r, receipt):
    selection = receipt.get('daily_selection')
    if not selection or not receipt.get('committed_at'):
        return
    # Recover first publication's cohort after a crash between publication and capture.
    with query.connection(r) as db:
        published=[json.loads(row[0]) for row in db.execute('SELECT payload FROM receipts')]
    same_day=[p for p in published if p.get('committed_at') and p.get('daily_selection',{}).get('day')==selection['day']]
    receipt=min(same_day,key=lambda p:(p['stored_at'],p['candidate_id']))
    selection=receipt['daily_selection']
    candidate = analysis_store.candidate(a, receipt['candidate_id'])
    # The first committed cohort is retained even when subsequent intraday ranking changes.
    shadow_receipt = dict(receipt, outcome='published')
    shadow_receipt.pop('daily_selection', None)
    decisions = make_decisions(candidate, shadow_receipt)
    ranks = {x['record_id']: x['selection'] for x in candidate['records']}
    discovery = sorted(candidate['records'], key=lambda x: (
        -(x['selection']['discovery_shadow_score'] if x['selection']['discovery_shadow_score'] is not None else float('-inf')), x['symbol']))
    discovery_top = {x['record_id'] for x in discovery[:selection['daily_limit']] if x['selection']['discovery_shadow_score'] is not None}
    with closing(sqlite3.connect(a)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        first = db.execute('SELECT candidate_id FROM selection_cohorts WHERE day=?', (selection['day'],)).fetchone()
        if not first:
            db.execute('INSERT INTO selection_cohorts VALUES(?,?)', (selection['day'], receipt['candidate_id']))
            for decision in decisions:
                rid = decision['record_id']
                key = identity({'day': selection['day'], 'market': decision['market'], 'symbol': decision['symbol']})
                meta = dict(ranks[rid], selected=rid in selection['selected_record_ids'], discovery_shadow_selected=rid in discovery_top)
                db.execute('INSERT OR IGNORE INTO selection_observations VALUES(?,?,?,?,NULL)',
                           (key, selection['day'], canonical(decision), canonical(meta)))
        # Finite recent cohort review. Pending/blocked is never a zero return.
        rows = db.execute('SELECT id,day,decision,metadata,result FROM selection_observations ORDER BY day DESC,id LIMIT 400').fetchall()
    results = []
    for key, date, raw, meta, old in rows:
        decision = json.loads(raw)
        result = calculate(decision, *paper_store.point_choices(a, decision))
        result.update(cohort_day=date, selection=json.loads(meta))
        if old and result['net_return_pct'] is None:
            previous=json.loads(old)
            retained=previous if previous.get('net_return_pct') is not None else previous.get('last_valid_result')
            if retained:result['last_valid_result']=retained
        results.append((key, result))
    with closing(sqlite3.connect(a)) as db, db:
        db.executemany('UPDATE selection_observations SET result=? WHERE id=?', [(canonical(value), key) for key, value in results])
    publication.publish_document(r, 'performance', 'selection-shadow', {
        'id': 'selection-shadow', 'label': '추천 선정 기준 비교 관측',
        'state': 'observed' if any(v['state']=='observed' for _,v in results) else 'waiting',
        'rows': [v for _, v in results], 'total_decisions': len(results),
        'summary': '같은 검증 통과 후보군의 단순 순위·발굴 점수 비교 · 자동 승격 없음',
        'limitation': '최근 최대400건, 첫 후속 완료 종가와 고정 비용 가정의 가격 변화 관측. 체결·포트폴리오 수익이 아니며 옛 위원회 점수는 입력 부재로 평가 불가.'})
