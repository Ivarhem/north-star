"""Explainable ranking after independent qualification; no target/stop or order use."""
from zoneinfo import ZoneInfo
from .domain import instant
from .universe_screen import metrics

VERSION = 'kr-daily-selection-v1'


def rules(policy):
    value = policy.get('recommendation_selection')
    if value is None:
        return None
    if (not isinstance(value, dict) or value.get('version') != VERSION
            or value.get('markets') != ['KR'] or value.get('timezone') != 'Asia/Seoul'
            or type(value.get('daily_limit')) is not int or not 1 <= value['daily_limit'] <= 10
            or value.get('rank') != 'return_20_desc_symbol_asc' or not value.get('source_ref')):
        raise ValueError('recommendation_selection_policy_invalid')
    return value


def day(at):
    return instant(at).astimezone(ZoneInfo('Asia/Seoul')).date().isoformat()


def rank(records, policy):
    config = rules(policy)
    if config is None:
        return records, []
    eligible, excluded = [], []
    for record in records:
        reasons = []
        if record.get('market') not in config['markets']:
            reasons.append('market_paused')
        prices = [s for s in record['sources'] if s.get('kind') == 'daily_bar']
        values = metrics(prices[0]) if len(prices) == 1 else {}
        score = values.get('return_20_pct')
        if score is None:
            reasons.append('selection_history_unavailable')
        if score is not None and score <= 0:
            reasons.append('selection_nonpositive_trend')
        item = dict(record, selection={
            'version': VERSION, 'rank_metric': 'return_20_pct', 'rank_value': score,
            'rank': None, 'explanation': '검증 통과 후 최근 20거래일 수익률 내림차순, 동률은 티커순',
            'discovery_shadow_score': values.get('rank_score'),
            'legacy_committee_score': None, 'legacy_state': 'unavailable_missing_original_inputs',
            'disclosure_state': 'unknown', 'financial_state': 'unknown',
            'limitation': '공시·재무 검증 완료나 수익성 입증을 뜻하지 않음'})
        if reasons:
            item.update(reasons=sorted(set(item['reasons'] + reasons)), qualification='explanation_only')
            excluded.append(item)
        else:
            eligible.append(item)
    eligible.sort(key=lambda r: (-r['selection']['rank_value'], r['symbol'], r['record_id']))
    seen = set()
    unique = []
    for item in eligible:
        key = (item['market'], item['symbol'])
        if key in seen:
            excluded.append(dict(item, reasons=['selection_duplicate_symbol'], qualification='explanation_only'))
            continue
        seen.add(key)
        item['selection']['rank'] = len(unique) + 1
        unique.append(item)
    return unique, excluded


def admit(db, candidate, prepared):
    """Called in the publisher transaction. First successful batch freezes the day."""
    config = candidate.get('recommendation_selection')
    if not config or candidate['scope'] != 'recommendations':
        return candidate['records'], None
    rules({'recommendation_selection': config})
    date = day(prepared)
    if day(candidate['analysis_completed_at']) != date:
        raise ValueError('selection_day_changed_before_publication')
    # Include pre-rollout publications on this KST day: never reset a quota by deploying.
    import json
    history = db.execute("SELECT id,payload FROM generations WHERE scope='recommendations'").fetchall()
    prior = set()
    frozen = False
    for generation_id, payload in history:
        generation = json.loads(payload)
        if day(generation['published_at']) != date:
            continue
        frozen = True
        for row in db.execute('SELECT payload FROM records WHERE generation_id=?', (generation_id,)):
            record = json.loads(row[0])
            if record.get('market') == 'KR':
                prior.add(record['symbol'])
    records = candidate['records']
    if any(r.get('market') != 'KR' or r.get('qualification') != 'eligible' for r in records):
        raise ValueError('selection_unqualified_record')
    if any(not r.get('selection') or r['selection'].get('version') != VERSION for r in records):
        raise ValueError('selection_rank_missing')
    records = sorted(records, key=lambda r: (-r['selection']['rank_value'], r['symbol'], r['record_id']))
    if len({r['symbol'] for r in records}) != len(records):
        raise ValueError('selection_duplicate_symbol')
    admitted = ([r for r in records if r['symbol'] in prior] if frozen else records)[:config['daily_limit']]
    return admitted, {'version': VERSION, 'day': date, 'timezone': config['timezone'],
        'daily_limit': config['daily_limit'], 'frozen': True, 'previously_exposed_count': len(prior),
        'legacy_day_over_limit': len(prior) > config['daily_limit'],
        'qualified_count': len(records), 'selected_count': len(admitted),
        'not_selected_count': len(records) - len(admitted),
        'reason': 'same_day_frozen_membership' if frozen else 'first_successful_batch',
        'selected_record_ids': [r['record_id'] for r in admitted]}
