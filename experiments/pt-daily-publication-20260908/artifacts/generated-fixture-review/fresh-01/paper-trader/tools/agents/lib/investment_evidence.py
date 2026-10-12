"""Read-only upstream adapter and transactional, deterministic evidence analysis.

No broker, account, recommendation mutation, model, or network imports.
All times received from upstream retain their original precision; acceptance is local.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
from . import source_time

VERSION = 'investment_evidence.v3_daily_publication'
from . import article_publication
GAIN_MIN_PCT = 5.0  # Display-only sharp-rise criterion; never a trading threshold.
INPUTS = {'recommendations': ('recommendations_latest', 'items'),
          'issues': ('market_issue_scout_latest', 'issues'),
          'news': ('market_news_issue_scout_latest', 'issues'),
          'gainers': ('market_mover_seed_latest', 'items')}
SCOPES = ('recommendations', 'issues', 'gainers')
TECH = {
    'atr14_pct': ('ATR 비율', '14 거래일 단순 TR 평균 / 현재 종가', '%'),
    'adx14': ('방향 강도 (upstream adx14)', '14 거래일 DI의 단일 DX; Wilder ADX 아님', ''),
    'mfi14': ('MFI', '14 거래일 양/음 typical-price 거래대금 비율', ''),
    'cmf20': ('CMF', '20 거래일 종가 위치 가중 거래량 / 총거래량', ''),
    'return_5d_pct': ('5일 수익률', '5 거래일 전 종가 대비', '%'),
    'return_20d_pct': ('20일 수익률', '20 거래일 전 종가 대비', '%'),
    'near_20d_high_pct': ('20일 고가 거리', '현재 종가 / 최근 20 거래일 고가 - 1', '%'),
    'volume_surge_vs_20d': ('거래량 배율', '당일 / 당일 제외 직전 20 거래일 평균', '배'),
}


def now():
    return datetime.now(timezone.utc).isoformat()


def dumps(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(value):
    return hashlib.sha256(dumps(value).encode()).hexdigest()


def stamp(value):
    # Date-only and naive timestamps cannot support precise pre-event attribution.
    try:
        result = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return result.astimezone(timezone.utc) if result.tzinfo else None
    except (ValueError, TypeError):
        return None


def text(value, limit=1600):
    return str(value)[:limit] if isinstance(value, (str, int, float)) else None


def number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None


def symbol(value):
    value = str(value or '').strip().upper()
    return value if re.fullmatch(r'[A-Z0-9][A-Z0-9.\-]{0,19}', value) else None


def safe_url(value):
    if not isinstance(value, str) or any(ord(c) < 33 for c in value):
        return None
    try:
        p = urlsplit(value)
        return value if p.scheme in ('https', 'http') and p.hostname and not p.username and not p.password else None
    except ValueError:
        return None


def objects(value):
    if not isinstance(value, list) or any(not isinstance(x, dict) for x in value):
        raise ValueError('invalid_list_contract')
    return value


def gate_reasons(row):
    values = []
    for parent in (row, row.get('validation_basis') or {}, row.get('gate') or {}, row.get('trade_gate') or {}, row.get('risk_gate') or {}):
        if not isinstance(parent, dict):
            continue
        for key in ('surface_exclusion_reasons', 'exclusion_reasons', 'gate_reasons', 'rejection_reasons', 'promotion_blockers', 'blockers'):
            raw = parent.get(key) or []
            for value in raw if isinstance(raw, list) else [raw]:
                if isinstance(value, dict):
                    value = ' · '.join(str(value[k]) for k in ('code', 'label', 'reason', 'detail') if isinstance(value.get(k), str))
                if text(value):
                    values.append(text(value))
    return sorted(set(values))


def source_key(raw):
    return 'src_' + digest(safe_url(raw['url']) or raw['source_id'] or raw['id'] or [raw['source'], raw['title']])[:24]


def issue_identity(scope, row):
    explicit = row.get('event_id')
    upstream = str(row.get('issue_id') or '')
    match = re.fullmatch(r'(.+)_(\d{8})_\d{4}', upstream)
    if explicit:
        identity = ['event', explicit]
    elif match and row.get('type') in ('dynamic_market_issue_cluster', 'news_first_market_issue'):
        # Execution dates/minutes are not event dates. Only observed price dates
        # may split daily clusters; re-wrapping yesterday's data keeps its identity.
        # News source identities distinguish different stories sharing a theme/day.
        news_sources = sorted(safe_url(s.get('url')) or str(s.get('source_id') or s.get('title')) for s in row.get('sources', [])) if scope == 'news' else []
        observation_days = sorted({str(m['latest_date'])[:10] for m in row.get('members', []) if m.get('latest_date')}) if scope == 'issues' else []
        identity = ['cluster', match[1], observation_days, news_sources]
    else:
        identity = ['upstream', upstream] if upstream else ['unidentified', row.get('label'), row.get('theme_hint'), row.get('affected_symbols'), row.get('mentioned_symbols')]
    return 'issue_' + digest([scope, row.get('type'), row.get('market'), identity])[:24]


def input_key(inputs):
    semantic = json.loads(dumps(inputs))
    for scope in ('issues', 'news'):
        if semantic[scope] is not None:
            semantic[scope].pop('as_of', None)  # freshness belongs to the attempt, not analysis identity
            for row in semantic[scope]['rows']:
                row.pop('upstream_id', None)
    for packet in semantic.values():
        if packet:
            packet.pop('as_of', None)  # Producer wrapper time is attempt/provenance metadata.
            packet.pop('publication_guard', None)
            packet.pop('run_id', None)
            packet.pop('stage_run_id', None)
            # Policy reevaluation does not create another immutable analysis.
            for row in packet['rows']:
                for source in row.get('sources', []):
                    source.pop('fetched_at', None)
                if row.get('record_kind') == 'observed_gainer' and row.get('as_of') == (row.get('source_time') or {}).get('fetched_at'):
                    row.pop('as_of', None)
                for temporal in [row.get('source_time'), *[s.get('source_time') for s in row.get('sources', [])],
                                 *[m.get('source_time') for m in row.get('member_observations', [])]]:
                    if temporal:
                        temporal.pop('validity_contract', None)
                        temporal.pop('fetched_at', None)
    return digest([VERSION, article_publication.VERSION, semantic])


def read_inputs(source_db: Path | None, mirrors: Path):
    """Read only four exact public-research keys; never initialize the source DB.

    Prefer DB unless a workspace mirror is newer (same policy as existing runtime).
    No /tmp scan, credential loading, holdings, price universe or broker queries.
    """
    result = {}
    conn = None
    if source_db and source_db.exists():
        conn = sqlite3.connect(source_db.resolve().as_uri() + '?mode=ro', uri=True)
        conn.execute('BEGIN')
    try:
        for scope, (key, _) in INPUTS.items():
            payload = None
            updated = None
            if conn:
                try:
                    row = conn.execute('SELECT payload_json, updated_at FROM latest_artifacts WHERE artifact_key=?', (key,)).fetchone()
                except sqlite3.OperationalError as exc:
                    if 'no such table' not in str(exc):
                        raise
                    row = None
                if row:
                    payload, updated = row
            mirror = mirrors / (key + '.json')
            if mirror.exists() and (payload is None or (stamp(updated) and mirror.stat().st_mtime > stamp(updated).timestamp())):
                payload = mirror.read_text(encoding='utf-8')
            result[scope] = json.loads(payload) if payload is not None else None
        return result
    finally:
        if conn:
            conn.close()


def project(inputs):
    """Allowlist fields before hashing/storage: raw upstream payloads never escape."""
    result = {}
    for scope, (_, field) in INPUTS.items():
        packet = inputs.get(scope)
        if packet is None:
            result[scope] = None
            continue
        if not isinstance(packet, dict) or field not in packet:
            raise ValueError('invalid_' + scope + '_contract')
        rows = [(r, 'items') for r in objects(packet[field])]
        if scope == 'recommendations':
            rows += [(r, 'research_watch_items') for r in objects(packet.get('research_watch_items', []))]
        projected = []
        for row, origin in rows:
            if scope in ('issues', 'news'):
                members = objects(row.get('members', [])) + objects((row.get('price_confirmation') or {}).get('symbols', []))
                relations = []
                for key in ('affected_symbols', 'mentioned_symbols'):
                    if not isinstance(row.get(key, []), list):
                        raise ValueError('invalid_symbol_list')
                    relations += [{'symbol': symbol(s), 'basis': key} for s in row.get(key, []) if symbol(s)]
                relations += [{'symbol': symbol(m.get('symbol')), 'basis': 'members'} for m in members if symbol(m.get('symbol'))]
                sources = []
                for source in objects(row.get('sources', [])) + objects(row.get('narrative_sources', [])):
                    projected_source = {k: text(source.get(k)) for k in ('source_id', 'id', 'revision', 'title', 'url', 'published_at', 'modified_at', 'fetched_at', 'content_hash', 'supersedes', 'first_seen_at', 'accepted_at', 'snippet', 'summary', 'source', 'domain', 'correction_note')}
                    projected_source['source_time'] = source_time.contract(source, kind='article', value=source.get('published_at'))
                    projected_source['provider_date_raw'] = text(source.get('provider_date_raw'))
                    projected_source['title_date'] = text(source.get('title_date'))
                    projected_source['snippet'] = projected_source['snippet'] or projected_source['summary']
                    sources.append(projected_source)
                projected.append({
                    'semantic_id': issue_identity(scope, row),
                    'upstream_id': text(row.get('event_id') or row.get('issue_id')),
                    'upstream_revision': text(row.get('revision')),
                    'type': text(row.get('type')), 'market': text(row.get('market')),
                    'label': text(row.get('label')), 'theme': text(row.get('theme_hint')),
                    'relations': sorted(relations, key=dumps), 'sources': sorted(sources, key=dumps),
                    'narrative': text(row.get('narrative')), 'narrative_status': text(row.get('narrative_status')),
                    'importance': number(row.get('impact_score')), 'expected_impact': text(row.get('expected_impact')),
                    'first_seen_at': text(row.get('first_seen_at')), 'accepted_at': text(row.get('accepted_at')),
                    'correction_note': text(row.get('correction_note')),
                    'avg_1d_return_pct': number(row.get('avg_1d_return_pct', (row.get('price_confirmation') or {}).get('avg_1d_return_pct'))),
                    'avg_5d_return_pct': number(row.get('avg_5d_return_pct')),
                    'avg_volume_spike': number(row.get('avg_volume_spike', (row.get('price_confirmation') or {}).get('avg_volume_spike'))),
                    'price_as_of': text((row.get('price_confirmation') or {}).get('as_of')),
                    'member_observations': [dict({k: text(m.get(k)) for k in ('symbol', 'latest_date', 'return_1d_pct', 'return_5d_pct', 'return_20d_pct', 'volume_spike')}, source_time=source_time.contract(dict(m, market=m.get('market') or row.get('market')), kind='daily_bar', value=m.get('latest_date'))) for m in members],
                    'source_time': source_time.contract(row.get('price_confirmation') or {}, kind='unknown', value=(row.get('price_confirmation') or {}).get('as_of')),
                })
            else:
                sym = symbol(row.get('symbol'))
                if not sym:
                    raise ValueError('invalid_symbol')
                if scope == 'gainers' and (number(row.get('change_pct')) is None or row['change_pct'] < GAIN_MIN_PCT):
                    continue
                basis = row.get('validation_basis') or {}
                tech = row.get('technical_risk_context') or basis.get('technical_risk_context') or {}
                kind = 'research_watch' if origin == 'research_watch_items' or row.get('recommendation_bucket') == 'research_watch' else 'recommendation'
                projected.append({
                    'record_kind': kind if scope == 'recommendations' else 'observed_gainer',
                    'trade_eligible': row.get('trade_eligible') is True and kind != 'research_watch' and scope == 'recommendations',
                    'gate_reasons': gate_reasons(row) if scope == 'recommendations' else [],
                    'candidate_observed_at': text(row.get('run_at') or packet.get('run_at')) if kind == 'research_watch' and scope == 'recommendations' else None,
                    'upstream_direction': text(row.get('direction')),
                    'symbol': sym, 'name': text(row.get('name')), 'market': text(row.get('market')),
                    'recommendation_history_id': text(row.get('recommendation_history_id')),
                    'recommended_at': text(row.get('run_at') or packet.get('run_at')) if scope == 'recommendations' and kind != 'research_watch' else None,
                    'action': text(row.get('action')) if scope == 'recommendations' else None,
                    'reason': text(row.get('recommendation_reason') or row.get('reason_summary')) if scope == 'recommendations' else None,
                    'as_of': text(row.get('analysis_price_date') or row.get('latest_price_date') or row.get('captured_at')),
                    'technical_as_of': text(tech.get('as_of') or tech.get('observed_at') or row.get('analysis_price_date') or row.get('latest_price_date')),
                    'price': number(row.get('analysis_price', row.get('last_price', row.get('price')))),
                    'volume': number(row.get('volume')), 'change_pct': number(row.get('change_pct')),
                    'source': text(row.get('source')), 'data_timing': text(row.get('data_timing')),
                    'technical': {k: number(tech.get(k)) for k in TECH},
                    'obv_trend': text(tech.get('obv_trend')),
                    'risk_summary': text(row.get('risk_summary')),
                    'source_time': source_time.contract(dict(row, fetched_at=row.get('fetched_at') or (row.get('captured_at') if scope == 'gainers' else None)), kind='daily_bar' if scope == 'recommendations' else 'intraday_price', value=(row.get('analysis_price_date') or row.get('latest_price_date')) if scope == 'recommendations' else row.get('provider_timestamp')),
                })
        result[scope] = {'as_of': text(packet.get('run_at')), 'status': text(packet.get('status') or (packet.get('contract') or {}).get('status') or ('ok' if rows else 'unknown')),
                         'run_id': text(packet.get('pipeline_run_id') or (packet.get('lineage') or {}).get('pipeline_run_id')),
                         'stage_run_id': text(packet.get('stage_run_id')),
                         'publication_guard': packet.get('publication_guard'),
                         'rows': sorted({dumps(r): r for r in projected}.values(), key=dumps)}
    return result


def connect(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=15, isolation_level=None)
    conn.executescript('''
    CREATE TABLE IF NOT EXISTS snapshots(id TEXT PRIMARY KEY, generated_at TEXT, complete INTEGER, payload TEXT);
    CREATE TABLE IF NOT EXISTS revisions(kind TEXT, entity_id TEXT, revision INTEGER, content_hash TEXT, first_seen_at TEXT, accepted_at TEXT, payload TEXT, PRIMARY KEY(kind,entity_id,revision));
    CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY, attempted_at TEXT, state TEXT, snapshot_id TEXT, payload TEXT);
    CREATE TABLE IF NOT EXISTS corrections(id INTEGER PRIMARY KEY, target_id TEXT, recorded_at TEXT, author TEXT, note TEXT);
    CREATE TABLE IF NOT EXISTS provenance(entity_id TEXT, token TEXT, payload TEXT, PRIMARY KEY(entity_id,token));
    CREATE TABLE IF NOT EXISTS original_rationales(identity TEXT PRIMARY KEY, payload TEXT);
    CREATE TABLE IF NOT EXISTS scope_publications(scope TEXT PRIMARY KEY, snapshot_id TEXT, published_at TEXT, payload TEXT);
    ''')
    return conn


def revision(conn, kind, entity_id, content, at, metrics, clock=None):
    old = conn.execute('SELECT revision, content_hash, first_seen_at, payload FROM revisions WHERE kind=? AND entity_id=? ORDER BY revision DESC LIMIT 1', (kind, entity_id)).fetchone()
    def analysis_content(value):
        if isinstance(value, dict):
            return {k: analysis_content(v) for k, v in value.items() if k not in ('validity_contract', 'time_class', 'fetched_at')}
        return [analysis_content(v) for v in value] if isinstance(value, list) else value
    hashed = digest(analysis_content(content))
    if old and old[1] == hashed:
        metrics['reused_analyses'] += 1
        return json.loads(old[3])
    if old:
        metrics['changed_analyses'] += 1
    else:
        metrics['new_analyses'] += 1
        if kind == 'source':
            metrics['unique_new_sources'] += 1
    item = dict(content, id=entity_id, revision=(old[0] + 1 if old else 1),
                first_seen_at=(old[2] if old else at), accepted_at=at, analysis_generated_at=at)
    completed_at = clock() if clock else at
    item.update(analysis_started_at=at, analysis_completed_at=completed_at, stored_at=completed_at,
                local_first_recorded_at=item['first_seen_at'])
    conn.execute('INSERT INTO revisions VALUES(?,?,?,?,?,?,?)', (kind, entity_id, item['revision'], hashed, item['first_seen_at'], at, dumps(item)))
    return item


def source_analysis(source):
    url = safe_url(source['url'])
    return {**source, 'url': url, 'upstream_first_seen_at': source['first_seen_at'], 'upstream_accepted_at': source['accepted_at'],
            'upstream_revision': source['revision'], 'upstream_id': source['source_id'] or source['id'],
            'fact': source['title'] or '출처 제목 미제공',
            'interpretation': '수집된 기사 제목/요약입니다. 원문 사실·종목별 영향은 독립 검증되지 않았습니다.',
            'unknowns': ([] if url else ['유효한 원문 링크 없음']) + ([] if stamp(source['published_at']) else ['발표시각 미확인 또는 날짜 단위']),
            'pre_event_performance_eligible': False}


def temporal_link(source, recommended_at):
    rec, pub, accepted = stamp(recommended_at), stamp(source.get('published_at')), stamp(source.get('accepted_at'))
    if not rec or not pub:
        return 'unknown_time'
    if pub > rec or (accepted and accepted > rec):
        return 'later_context'
    return 'available_before_recommendation_not_performance_proof'


def build(conn, inputs, at, metrics, clock=None):
    sources, issues, records = {}, [], []
    source_candidates = {}
    for scope in ('issues', 'news'):
        for row in (inputs.get(scope) or {}).get('rows', []):
            for raw in row['sources']:
                sid = source_key(raw)
                variant = dict(raw, producer=scope)
                if variant not in source_candidates.setdefault(sid, []):
                    source_candidates[sid].append(variant)
    for sid, variants in sorted(source_candidates.items()):
        variants.sort(key=dumps)
        merged = dict(variants[0])
        conflicts = []
        for field in ('title', 'url', 'published_at', 'snippet'):
            values = sorted(set(v[field] for v in variants if v.get(field)))
            if field == 'published_at' and len(values) > 1:
                precise = [v for v in values if stamp(v)]
                if precise and all(stamp(v) == stamp(precise[0]) if stamp(v) else v == precise[0][:10] for v in values):
                    values = [precise[0]]
            if len(values) > 1:
                conflicts.append(field)
                merged[field] = None
            else:
                merged[field] = values[0] if values else None
        if 'title' in conflicts:
            merged['title'] = '생산자별 제목 상충 · 원문 확인 필요'
        content = source_analysis(merged)
        content['metadata_variants'] = variants
        content['conflicting_fields'] = conflicts
        content['source_quality'] = 'metadata_conflict' if conflicts else 'compatible'
        content['upstream_aliases'] = sorted([{'producer': v['producer'], 'upstream_id': v['source_id'] or v['id'], 'upstream_revision': v['revision'], 'upstream_first_seen_at': v['first_seen_at'], 'upstream_accepted_at': v['accepted_at']} for v in variants], key=dumps)
        content['fact'] = content['title'] or '출처 제목 미제공'
        content['unknowns'] = ([] if content['url'] else ['유효한 원문 링크 없음']) + ([] if stamp(content['published_at']) else ['발표시각 미확인 또는 날짜 단위'])
        if conflicts:
            content['unknowns'].append('생산자 메타데이터 상충: ' + ', '.join(conflicts) + ' · 해당 출처의 해석만 보류')
        pub = stamp(content['published_at'])
        content['time_class'] = ('future_time' if pub > stamp(at) else ('historical' if (stamp(at) - pub).total_seconds() > 7 * 86400 else 'dated')) if pub else 'unknown_time'
        sources[sid] = revision(conn, 'source', sid, content, at, metrics, clock)
    for scope in ('issues', 'news'):
        for row in (inputs.get(scope) or {}).get('rows', []):
            refs = sorted(set(source_key(s) for s in row['sources']))
            iid = row['semantic_id']
            facts = [f"중요도 {row['importance']} (투자 영향 방향과 별개)" if row['importance'] is not None else '중요도 값 없음']
            for key, label in [('avg_1d_return_pct', '구성종목 평균 1일 등락률 %'), ('avg_5d_return_pct', '구성종목 평균 5일 등락률 %'), ('avg_volume_spike', '구성종목 평균 거래량 배율')]:
                if row[key] is not None:
                    facts.append(f'{label}: {row[key]}')
            facts.append('생산자 분석 기준 시각: ' + str(inputs[scope]['as_of'] or '미확인') + ' (원문 발행·수집·가격 관측시각과 별개)')
            if row['avg_volume_spike'] is not None:
                facts.append('거래량 비교 기준: ' + ('당일 제외 직전 20 거래일 평균 대비' if row['type'] == 'dynamic_market_issue_cluster' else 'news scout: 확보된 직전 최대 21개 일봉 평균 대비; 실제 표본 수 미제공'))
            for member in row['member_observations']:
                facts.append(f"구성종목 {member['symbol']} · 기준일 {member['latest_date'] or '미확인'} · 전일 종가 대비 {member['return_1d_pct'] or '미제공'}% · 5거래일 전 대비 {member['return_5d_pct'] or '미제공'}% · 거래량 배율 {member['volume_spike'] or '미제공'}")
            contrary = ['기사 검색/가격 동행만으로 기업 수익 변화나 주가 원인을 확정할 수 없습니다.']
            impact = row['expected_impact']
            move = row['avg_1d_return_pct']
            if (impact == 'positive' and move is not None and move < 0) or (impact == 'negative' and move is not None and move > 0):
                contrary.append(f'뉴스 방향({impact})과 관측 등락({move}%)이 상충합니다.')
            unknowns = ['회사별 실적 영향과 명시적 원인 설명은 미검증']
            if not refs:
                unknowns.append('외부 출처 미제공: 가격 기반 이슈 관측만 있음')
            if not row['relations']:
                unknowns.append('추적 가능한 종목 관계 없음: 종목 연결하지 않음')
            if any(sources[sid]['conflicting_fields'] for sid in refs):
                unknowns.append('연결 출처 일부 메타데이터 상충: 원문 해석은 보류하고 나머지 관측을 보존')
            item = {k: v for k, v in row.items() if k != 'sources'}
            item['producer_scope'] = scope
            item['publication_basis'] = {
                'articles': [{'id':source_key(s),'title':s.get('title'),'source_time':dict(s['source_time'],provider_value=s.get('published_at'))} for s in row['sources']],
                'prices': [o for o in observations(scope,[row]) if o['kind'] != 'source']}
            item['upstream_first_seen_at'] = row['first_seen_at']
            item['upstream_accepted_at'] = row['accepted_at']
            item.update(scope='issues', source_ids=refs, source_revisions={sid: sources[sid]['revision'] for sid in refs}, as_of=inputs[scope]['as_of'], facts=facts,
                        interpretation=f"해석: upstream 예상 영향 {impact or '미제공'}. 중요도는 호재 점수가 아닙니다.",
                        upstream_narrative_label='기존 생산자 설명 (검색 후보/가설 포함, 확정 원인 아님)',
                        opposing_evidence=contrary, unknowns=unknowns,
                        reconsideration=['연결 기업을 명시한 원문과 발표시각 확인 시 영향 해석 재검토', f"다음 종가에서 현재 평균 등락 {move if move is not None else '미확인'}%의 방향 유지/반전 확인"],
                        pre_event_performance_eligible=False)
            issues.append(revision(conn, 'record', iid, item, at, metrics, clock))
    records.extend(issues)
    for scope in ('recommendations', 'gainers'):
        for row in (inputs.get(scope) or {}).get('rows', []):
            refs, links = set(), []
            for issue in issues:
                matching = [r for r in issue['relations'] if r['symbol'] == row['symbol']]
                if matching:
                    refs.update(issue['source_ids'])
                    links.append({'issue_id': issue['id'], 'basis': matching, 'relationship': 'upstream_company_association_not_causation'})
            facts = [f"가격 {row['price']} · 기준 {row['as_of'] or '미확인'}" if row['price'] is not None else '가격 관측값 없음']
            facts.append('가격 자료 경로: ' + (row['source'] or ('기존 recommendation_agent의 사전 계산 가격' if scope == 'recommendations' else '원본 공급자 미제공')))
            if row['data_timing']:
                facts.append('시세 특성: ' + row['data_timing'] + ' (확정 종가 여부 별도 확인)')
            if scope == 'recommendations':
                facts.append('기술/가격은 현재 수집한 upstream 추천 입력입니다. 추천 당시 이용가능 여부는 독립 검증되지 않았으며 사전 성과 근거로 사용하지 않습니다.')
                if row['as_of'] and row['recommended_at'] and row['as_of'][:10] > row['recommended_at'][:10]:
                    facts.append('추천일 이후 가격/기술 자료: 사후 맥락으로만 표시')
            if row['volume'] is not None:
                facts.append(f"거래량 {row['volume']} · 기준 {row['as_of'] or '미확인'}")
            if row['change_pct'] is not None:
                facts.append(f"당일 등락률 {row['change_pct']}% · 전일 대비 upstream 관측")
            tech = [{'key': k, 'label': label, 'value': row['technical'][k], 'period_and_basis': basis, 'unit': unit, 'as_of': row['technical_as_of'], 'source': 'recommendation_agent.technical_risk_context'} for k, (label, basis, unit) in TECH.items() if row['technical'][k] is not None]
            unknowns = []
            if not tech:
                unknowns.append('기술 지표 수치 미제공: 신호 이름으로 값을 추정하지 않음')
            if row['volume'] is None:
                unknowns.append('절대 거래량 미제공')
            if not row['as_of']:
                unknowns.append('가격/기술 관측 기준시각 미확인')
            elif not stamp(row['as_of']):
                unknowns.append('가격/기술 기준은 날짜 단위: 장중 선후관계 미확인')
            if not row['source']:
                unknowns.append('가격 원문 링크/공급자 입력 미제공')
            opposing = ['가격·거래량 지표는 상관된 보조 관측이며 독립 투표가 아닙니다. 거래량만으로 기관 매수를 추정하지 않습니다.']
            reconsider = []
            for key, threshold, direction, description in [('mfi14', 80, 'above', 'MFI 80 이상 과열 여부'), ('cmf20', 0, 'below', 'CMF 0 아래 전환 여부'), ('atr14_pct', 5, 'above', 'ATR 비율 5% 이상 변동성 확대 여부')]:
                value = row['technical'].get(key)
                if value is not None:
                    reconsider.append(f'다음 일봉에서 {description} 재확인 (현재 {value})')
                    if (direction == 'above' and value >= threshold) or (direction == 'below' and value < threshold):
                        opposing.append(f'약화 관측: {description} 조건에 해당 (현재 {value})')
            if row['risk_summary']:
                opposing.append('기존 추천 위험: ' + row['risk_summary'])
            if not reconsider:
                reconsider.append(f"다음 확정 종가·거래량 확보 후 현재 가격 {row['price'] if row['price'] is not None else '미확인'}와 비교")
            for issue in issues:
                if any(link['issue_id'] == issue['id'] for link in links):
                    opposing.append('연결 기사의 예상 영향과 가격 반응은 원문·가격 시점 확인 후 별도로 검토합니다.')
            interpretation = ('해석: 실제 등락률 5% 이상으로 관측된 상승 종목입니다. 추천 또는 사전 예측 성공이 아닙니다. 상승 원인은 미확인입니다.' if scope == 'gainers' else ('해석: 연구 관찰 후보입니다. 승인된 추천이 아니며 gate 미통과/제외 사유를 보존합니다.' if row['record_kind'] == 'research_watch' else '해석: 기존 추천 목록의 관측 자료입니다. 승인 여부는 보존한 trade_eligible와 gate 사유를 따릅니다.'))
            opposing.extend('기존 gate/제외 사유: ' + reason for reason in row['gate_reasons'])
            if scope == 'gainers' and links:
                interpretation += ' 연결 이슈는 생산자의 종목 관계에 따른 연관 정보이며 인과 설명이 아닙니다.'
            if row['technical'].get('return_5d_pct') is not None:
                interpretation += f" 최근 5일 가격 변화 {row['technical']['return_5d_pct']}%는 추세/되돌림 재검토의 비교 기준입니다."
            temporal = [{'source_id': sid, 'relation': ('research_only_not_recommendation' if row['record_kind'] == 'research_watch' else temporal_link(sources[sid], row['recommended_at'])) if scope == 'recommendations' else 'post_move_observation', 'pre_event_performance_eligible': False} for sid in sorted(refs)]
            rid = 'rec_' + digest([row['symbol'], row['record_kind'], row['recommendation_history_id'] or row['recommended_at'] or row['candidate_observed_at']])[:24] if scope == 'recommendations' else 'gainer_' + digest([row['symbol'], row['as_of']])[:24]
            item = dict(row, scope=scope, source_ids=sorted(refs), source_revisions={sid: sources[sid]['revision'] for sid in refs}, issue_links=links, temporal_links=temporal, facts=facts,
                        technical_observations=tech, interpretation=interpretation, opposing_evidence=opposing,
                        unknowns=unknowns, reconsideration=reconsider, cause_status='unknown' if scope == 'gainers' else 'not_applicable', pre_event_performance_eligible=False)
            if scope == 'recommendations':
                original = conn.execute('SELECT payload FROM original_rationales WHERE identity=?', (rid,)).fetchone()
                if not original:
                    # Upgrade safely from v1: first stored rationale remains the first accepted one.
                    legacy_id = 'rec_' + digest([row['symbol'], row['recommended_at'], row['recommendation_history_id']])[:24]
                    legacy = conn.execute("SELECT payload FROM revisions WHERE kind='record' AND entity_id=? ORDER BY revision LIMIT 1", (legacy_id,)).fetchone() if row['record_kind'] != 'research_watch' else None
                    earlier = json.loads(legacy[0]) if legacy else item
                    origin = {'reason': earlier.get('reason'), 'recommended_at': earlier.get('recommended_at'), 'first_accepted_at': earlier.get('accepted_at', at),
                              'source_ids': earlier.get('source_ids', []), 'source_revisions': {sid: sources[sid]['revision'] for sid in refs if sid in earlier.get('source_ids', [])} if not legacy else {},
                              'technical_observations': earlier.get('technical_observations', []),
                              'information_set_status': 'first_collected_context_not_verified_recommendation_time_information', 'pre_event_performance_eligible': False}
                    conn.execute('INSERT INTO original_rationales VALUES(?,?)', (rid, dumps(origin)))
                else:
                    origin = json.loads(original[0])
                item['original_rationale'] = origin
                item['recommended_at'] = origin['recommended_at']
                item['rationale_status'] = 'retrospective_revision' if row['reason'] != origin['reason'] or sorted(refs) != origin['source_ids'] or {sid: sources[sid]['revision'] for sid in refs} != origin['source_revisions'] or tech != origin['technical_observations'] else 'first_accepted'
            records.append(revision(conn, 'record', rid, item, at, metrics, clock))
    return {'sources': list(sources.values()), 'records': records,
            'source_errors': [{'source_id': s['id'], 'fields': s['conflicting_fields']} for s in sources.values() if s['conflicting_fields']]}


def freshness(as_of, at):
    parsed, current = stamp(as_of), stamp(at)
    today = current.astimezone(ZoneInfo('Asia/Seoul')).date().isoformat()
    if not parsed:
        day = as_of if isinstance(as_of, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', as_of) else None
        state = ('stale' if day < today else 'future_time') if day and day != today else 'unknown_time'
        return {'as_of': as_of, 'state': state, 'age_seconds': None}
    age = (current - parsed).total_seconds()
    same_day = parsed.astimezone(ZoneInfo('Asia/Seoul')).date() == current.astimezone(ZoneInfo('Asia/Seoul')).date()
    return {'as_of': as_of, 'state': 'future_time' if age < 0 else ('fresh' if same_day else 'stale'), 'age_seconds': round(age)}


def observations(scope, rows):
    result = []
    for row in rows:
        if scope in ('recommendations', 'gainers'):
            result.append({'kind': 'price', 'entity': row['symbol'], 'as_of': row['as_of'], 'source_time': row['source_time']})
            if any(v is not None for v in row['technical'].values()):
                result.append({'kind': 'technical', 'entity': row['symbol'], 'as_of': row['technical_as_of'], 'source_time': dict(row['source_time'], provider_value=row['technical_as_of'], precision=source_time.precision(row['technical_as_of']))})
        else:
            result += [{'kind': 'source', 'entity': source_key(s), 'as_of': s['published_at'], 'source_time': s['source_time']} for s in row['sources']]
            result += [{'kind': 'member_price', 'entity': m['symbol'], 'as_of': m['latest_date'], 'source_time': m['source_time']} for m in row['member_observations']]
            if any(row[k] is not None for k in ('avg_1d_return_pct', 'avg_5d_return_pct', 'avg_volume_spike')) and not row['member_observations']:
                result.append({'kind': 'price_confirmation', 'entity': row['semantic_id'], 'as_of': row['price_as_of'], 'source_time': row['source_time']})
            if not row['sources'] and not row['member_observations']:
                result.append({'kind': 'issue_basis', 'entity': row['semantic_id'], 'as_of': None})
    return result


def temporal_policy():
    # Shared cron/CLI/API editorial policy; no trading calendar is inferred.
    path = Path(__file__).resolve().parents[3] / 'configs/research_pipeline.yaml'
    try:
        config = json.loads(path.read_text())
        policy = config.get('evidence_temporal') if isinstance(config,dict) else None
        return policy if isinstance(policy, dict) else {}
    except (OSError, ValueError):
        return {}


def refresh_coverage(cov, at, policy=None):
    policy = temporal_policy() if policy is None else policy
    contracts=policy.get('contracts') if isinstance(policy,dict) else None
    calendars=policy.get('calendars') if isinstance(policy,dict) else None
    contracts=contracts if isinstance(contracts,dict) else {}
    calendars=calendars if isinstance(calendars,dict) else {}
    for value in cov.values():
        for entry in value['inputs'].values():
            entry.update(freshness(entry['as_of'], at))
            for observation in entry.get('observations', []):
                temporal = observation.get('source_time') or source_time.contract({}, value=observation['as_of'])
                judgment = source_time.evaluate(temporal, at, calendars.get(temporal.get('market')),
                                               contracts.get(temporal.get('source_kind')) or temporal.get('validity_contract'))
                observation.update(state=judgment['state'], current_validity=judgment)
            entry['limitation_reasons'] = sorted({o['current_validity']['reason'] for o in entry.get('observations', []) if o['state'] != 'fresh'})
            entry['current_usable'] = (entry['availability'] != 'unavailable' and entry['upstream_status'] in ('ok', 'watch', 'ready', 'updated', 'completed')
                                       and stamp(entry['as_of']) is not None and entry['state'] != 'future_time'
                                       and (entry['state'] == 'fresh' if not entry.get('observations') else True)
                                       and all(o['state'] == 'fresh' for o in entry.get('observations', [])))
        present = all(e['availability'] != 'unavailable' and e['upstream_status'] in ('ok', 'watch', 'ready', 'updated', 'completed') for e in value['inputs'].values())
        value['current_usable'] = all(e['current_usable'] for e in value['inputs'].values()) and not value.get('source_errors')
        value['state'] = ('empty' if all(e['count'] == 0 for e in value['inputs'].values()) else 'available') if value['current_usable'] else ('partial' if present else 'unavailable')
        if value.get('gate_reason'):
            value.update(current_usable=False, state='unavailable')
        value['limitation_reasons'] = sorted({reason for e in value['inputs'].values() for reason in e.get('limitation_reasons', [])})
        if 'article_publication' in value:
            old = value['article_publication']
            value['article_publication'] = article_publication.selection(old['records'],at,policy,confirmed_empty=value['state']=='empty')
            if not value['article_publication']['current_usable']:
                value.update(current_usable=False,state='partial' if present else 'unavailable')
    return cov


def coverage(inputs, at, policy=None):
    out = {}
    for scope, keys in [('recommendations', ['recommendations']), ('issues', ['issues', 'news']), ('gainers', ['gainers'])]:
        entries = {k: {'availability': 'unavailable' if inputs[k] is None else ('empty' if not inputs[k]['rows'] else 'available'),
                       'count': len((inputs[k] or {}).get('rows', [])), 'upstream_status': (inputs[k] or {}).get('status'),
                       'observations': observations(k, (inputs[k] or {}).get('rows', [])),
                       **freshness((inputs[k] or {}).get('as_of'), at)} for k in keys}
        out[scope] = {'inputs': entries}
    return refresh_coverage(out, at, policy)


def attach_source_errors(cov, data, at, policy=None):
    failed_ids = {s['source_id'] for s in data.get('source_errors', [])}
    sources = {s['id']: s for s in data['sources']}
    for value in cov.values():
        for entry in value['inputs'].values():
            for obs in entry.get('observations', []):
                if obs['kind'] == 'source' and obs['entity'] in sources:
                    obs['as_of'] = sources[obs['entity']]['published_at']
                    # Merge compatible producer timestamps without replacing current policy.
                    obs['source_time']['provider_value'] = obs['as_of']
                    obs['source_time']['precision'] = source_time.precision(obs['as_of'])
    for scope in SCOPES:
        cov[scope]['source_errors'] = sorted({sid for row in data['records'] if row['scope'] == scope for sid in row['source_ids'] if sid in failed_ids})
        scoped = [row for row in data['records'] if row['scope'] == scope]
        cov[scope]['affected_record_ids'] = [row['id'] for row in scoped if failed_ids.intersection(row['source_ids'])]
        cov[scope]['unaffected_record_count'] = len(scoped) - len(cov[scope]['affected_record_ids'])
    return refresh_coverage(cov, at, policy)


def record_provenance(conn, inputs, at):
    for scope in ('issues', 'news'):
        for row in (inputs[scope] or {}).get('rows', []):
            payload = {'entity_id': row['semantic_id'], 'producer': scope, 'upstream_id': row['upstream_id'], 'upstream_revision': row['upstream_revision'], 'producer_run_at': inputs[scope]['as_of']}
            conn.execute('INSERT OR IGNORE INTO provenance VALUES(?,?,?)', (row['semantic_id'], digest(payload), dumps(dict(payload, first_recorded_at=at))))
            for source in row.get('sources', []):
                if source.get('fetched_at'):
                    collected = {'entity_id': source_key(source), 'producer': scope, 'published_at': source.get('published_at'),
                                 'fetched_at': source['fetched_at'], 'source_ref': source.get('url')}
                    conn.execute('INSERT OR IGNORE INTO provenance VALUES(?,?,?)', (collected['entity_id'], digest(collected), dumps(dict(collected, first_recorded_at=at))))


def run(store, loader, at=None, *, policy=None, guard=None, before_commit=None, clock=None):
    clock = clock or (now if at is None else None)
    at = at or now()
    start = time.monotonic()
    conn = connect(store)
    metrics = {'unique_new_sources': 0, 'new_analyses': 0, 'reused_analyses': 0, 'changed_analyses': 0, 'model_calls': 0, 'model_tokens': 0, 'analysis_mode': 'deterministic_upstream_reuse'}
    try:
        conn.execute('BEGIN IMMEDIATE')
        latest = conn.execute('SELECT attempted_at FROM attempts ORDER BY id DESC LIMIT 1').fetchone()
        if latest and stamp(at) and stamp(latest[0]) and stamp(at) < stamp(latest[0]):
            conn.execute('ROLLBACK')
            return {'state': 'superseded', 'attempted_at': at, 'current_usable': False,
                    'reason': 'newer_attempt_already_committed', 'metrics': metrics}
        # Load after acquiring writer lock so an older waiting run cannot publish stale input.
        inputs = project(loader())
        record_provenance(conn, inputs, at)
        key = input_key(inputs)
        policy = temporal_policy() if policy is None else policy
        cov = coverage(inputs, at, policy)
        previous = conn.execute('SELECT payload FROM snapshots WHERE id=?', (key,)).fetchone()
        if previous:
            data = json.loads(previous[0])
            metrics['reused_analyses'] = len(data['sources']) + len(data['records'])
            processing_state = 'checked_no_change'
        else:
            data = build(conn, inputs, at, metrics, clock) if clock else build(conn, inputs, at, metrics)
            processing_state = 'updated'
        attach_source_errors(cov, data, at, policy)
        cov['issues']['article_publication'] = article_publication.prepare(data,inputs,observations,at,policy,confirmed_empty=cov['issues']['state']=='empty',source_key=source_key)
        refresh_coverage(cov,at,policy)
        recommendation_guard = guard or (inputs.get('recommendations') or {}).get('publication_guard')
        rec_rows = (inputs.get('recommendations') or {}).get('rows', [])
        if recommendation_guard is not None or any(r.get('trade_eligible') for r in rec_rows):
            if not isinstance(recommendation_guard, dict) or recommendation_guard.get('state') != 'passed':
                cov['recommendations'].update(current_usable=False, state='unavailable', gate_reason=(recommendation_guard or {}).get('reason') or 'required_protection_unverified')
        complete = all(v['current_usable'] for v in cov.values()) and cov['issues']['article_publication']['current_usable']
        if not previous:
            packet = dict(data, id=key, schema=VERSION, generated_at=at, complete=complete, current_usable=complete, analysis_complete=True, coverage=cov,
                          analysis_started_at=at, analysis_completed_at=clock() if clock else at)
            # A->B->A retains the original immutable A; no duplicate publication.
            conn.execute('INSERT OR IGNORE INTO snapshots VALUES(?,?,?,?)', (key, at, int(complete), dumps(packet)))
        state = processing_state if complete else 'partial'
        metrics['processing_seconds'] = round(time.monotonic() - start, 6)
        receipt = dict(state=state, processing_state=processing_state, current_usable=complete, schema=VERSION, attempted_at=at, snapshot_id=key, coverage=cov, metrics=metrics,
                       validity_policy=policy, validity_policy_hash=source_time.policy_fingerprint(policy),
                       publication_guard=recommendation_guard, run_id=(guard or {}).get('run_id'), scope_content_ids={})
        publication_at = clock() if clock else at
        for scope in SCOPES:
            keys = ['issues', 'news'] if scope == 'issues' else [scope]
            provenance = {k: {'run_id': (inputs[k] or {}).get('run_id'), 'producer_run_at': (inputs[k] or {}).get('as_of'), 'stage_run_id': (inputs[k] or {}).get('stage_run_id')} for k in keys}
            scoped_records = [r for r in data['records'] if r['scope'] == scope]
            subset = cov['issues']['article_publication'] if scope == 'issues' else None
            if subset is not None:
                scoped_records = [r for r in scoped_records if r['id'] in subset['selected_record_ids']]
            content_id = digest([VERSION, scope, [(r['id'], r['revision']) for r in scoped_records], provenance if not scoped_records else None,
                                 [subset['selected_record_ids'],subset['policy_hash'],[(r['id'],r['price_verified']) for r in subset['records'] if r['eligible']]] if subset is not None else None])
            receipt['scope_content_ids'][scope] = content_id
            if not (subset['current_usable'] if subset is not None else cov[scope]['current_usable']):
                continue
            prior = conn.execute('SELECT payload FROM scope_publications WHERE scope=?', (scope,)).fetchone()
            if prior and json.loads(prior[0]).get('content_id') == content_id:
                continue
            publication = {'snapshot_id': key, 'published_at': publication_at, 'scope': scope,
                           'content_id': content_id,
                           'run_id': (guard or {}).get('run_id'), 'input_provenance': provenance,
                           'analysis_generated_at': max((r['analysis_generated_at'] for r in scoped_records), default=data.get('generated_at', at)), 'coverage': cov[scope],
                           'validity_policy_hash': receipt['validity_policy_hash'], 'schema': VERSION}
            if subset is not None:
                publication.update(selected_record_ids=subset['selected_record_ids'],article_publication=subset)
            # A repeated check does not rewrite publication identity or original time.
            conn.execute('INSERT INTO scope_publications VALUES(?,?,?,?) ON CONFLICT(scope) DO UPDATE SET snapshot_id=excluded.snapshot_id,published_at=excluded.published_at,payload=excluded.payload',
                         (scope, key, publication_at, dumps(publication)))
        conn.execute('INSERT INTO attempts(attempted_at,state,snapshot_id,payload) VALUES(?,?,?,?)', (at, state, key, dumps(receipt)))
        if before_commit:
            before_commit(conn)  # Isolated fault injection; transaction includes details and pointers.
        conn.execute('COMMIT')
        receipt['commit_completed_at'] = clock() if clock else at
        return receipt
    except Exception as exc:
        if conn.in_transaction:
            conn.execute('ROLLBACK')
        # Fixed error categories prevent raw paths, SQL or input payload leakage.
        receipt = {'state': 'failed', 'attempted_at': at, 'error': type(exc).__name__, 'metrics': dict(metrics, processing_seconds=round(time.monotonic() - start, 6))}
        conn.execute('INSERT INTO attempts(attempted_at,state,payload) VALUES(?,?,?)', (at, 'failed', dumps(receipt)))
        return receipt
    finally:
        conn.close()


def read_view(store, scope=None, sym=None, snapshot_id=None, at=None, *, policy=None):
    at = at or now()
    if scope and scope not in SCOPES:
        raise ValueError('invalid_scope')
    if sym is not None and not symbol(sym):
        raise ValueError('invalid_symbol')
    if not Path(store).exists():
        return {'status': {'state': 'not_run'}, 'snapshot': None, 'history': [], 'corrections': []}
    conn = sqlite3.connect(Path(store).resolve().as_uri() + '?mode=ro', uri=True)
    try:
        conn.execute('BEGIN')
        policy = temporal_policy() if policy is None else policy
        attempt = conn.execute('SELECT payload FROM attempts ORDER BY id DESC LIMIT 1').fetchone()
        status = json.loads(attempt[0]) if attempt else {'state': 'not_run'}
        success = next((r for r in conn.execute("SELECT attempted_at, snapshot_id, payload FROM attempts WHERE state IN ('updated','checked_no_change') ORDER BY id DESC") if json.loads(r[2]).get('current_usable') is True and json.loads(r[2]).get('schema') == VERSION), None)
        status['last_successful_at'] = success[0] if success else None
        if status.get('coverage'):
            refresh_coverage(status['coverage'], at or now(), policy)
            if status.get('publication_guard') and status['publication_guard'].get('state') != 'passed':
                status['coverage']['recommendations'].update(current_usable=False, state='unavailable')
            status['current_usable'] = all(v['current_usable'] for v in status['coverage'].values()) and status.get('schema') == VERSION
            if not status['current_usable'] and status['state'] != 'failed':
                status['state'] = 'partial'
        retained = conn.execute('SELECT id FROM snapshots WHERE complete=1 ORDER BY rowid DESC LIMIT 1').fetchone()
        selected = snapshot_id or (success[1] if success else (retained[0] if retained else status.get('snapshot_id')))
        row = conn.execute('SELECT payload FROM snapshots WHERE id=?', (selected,)).fetchone()
        packet = json.loads(row[0]) if row else None
        if packet:
            if selected == status.get('snapshot_id') and status.get('coverage'):
                packet['coverage'] = json.loads(dumps(status['coverage']))
            refresh_coverage(packet['coverage'], at or now(), policy)
            packet['current_usable'] = all(v['current_usable'] for v in packet['coverage'].values()) and packet.get('schema') == VERSION
            records = packet['records']
            linked = {link['issue_id'] for r in records if r.get('symbol') == symbol(sym) for link in r.get('issue_links', [])} if sym else set()
            packet['records'] = [r for r in records if (not scope or r['scope'] == scope) and (not sym or r.get('symbol') == symbol(sym) or r['id'] in linked)]
            ids = {s for r in packet['records'] for s in r['source_ids']}
            packet['sources'] = [s for s in packet['sources'] if s['id'] in ids]
        history = [{'id': r[0], 'generated_at': r[1], 'complete': bool(r[2])} for r in conn.execute('SELECT id, generated_at, complete FROM snapshots ORDER BY rowid DESC LIMIT 50')]
        corrections = [dict(id=r[0], target_id=r[1], recorded_at=r[2], author=r[3], note=r[4]) for r in conn.execute('SELECT * FROM corrections ORDER BY id DESC LIMIT 100')]
        has_provenance = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='provenance'").fetchone()
        provenance = [json.loads(r[0]) for r in conn.execute('SELECT payload FROM provenance ORDER BY rowid DESC LIMIT 300')] if has_provenance else []
        publications, scope_snapshots = {}, {}
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='scope_publications'").fetchone():
            for name, published_id, payload in conn.execute('SELECT scope,snapshot_id,payload FROM scope_publications'):
                meta = json.loads(payload)
                raw = conn.execute('SELECT payload FROM snapshots WHERE id=?', (published_id,)).fetchone()
                if not raw:
                    continue
                scoped_packet = json.loads(raw[0])
                prior_articles=(scoped_packet.get('coverage',{}).get('issues') or {}).get('article_publication')
                if prior_articles and name != 'issues':
                    checked_articles=article_publication.selection(prior_articles['records'],at,policy,confirmed_empty=prior_articles.get('confirmed_empty'))
                    scoped_packet['records']=article_publication.project_records(scoped_packet['records'],checked_articles)
                scoped_packet['records'] = [r for r in scoped_packet['records'] if r['scope'] == name and (not sym or r.get('symbol') == symbol(sym) or any(link.get('symbol') == symbol(sym) for link in r.get('relations', [])))]
                source_ids = {sid for r in scoped_packet['records'] for sid in r['source_ids']}
                scoped_packet['sources'] = [s for s in scoped_packet['sources'] if s['id'] in source_ids]
                same_content = meta.get('content_id') == (status.get('scope_content_ids') or {}).get(name) and meta.get('content_id') is not None
                cov = {name: json.loads(dumps((status.get('coverage') or {}).get(name) if same_content and name in (status.get('coverage') or {}) else meta['coverage']))}
                refresh_coverage(cov, at or now(), policy)
                meta.update(current_usable=cov[name]['current_usable'], checked_at=at or now(),
                            current_validity=cov[name], reused_in_current_attempt=same_content,
                            retained_from_previous_attempt=not same_content or not (status.get('coverage') or {}).get(name, {}).get('current_usable', False))
                if name == 'issues':
                    subset = cov[name].get('article_publication') or article_publication.selection([],at or now(),policy)
                    current_ids = set(meta.get('selected_record_ids',[])) & set(subset['selected_record_ids'])
                    subset = json.loads(dumps(subset))
                    subset.update(selected_record_ids=sorted(current_ids),eligible_count=len(current_ids),
                                  excluded_count=len({r['id'] for r in subset['records']})-len(current_ids),
                                  price_pending_count=sum(r['id'] in current_ids and not r['price_verified'] for r in subset['records']))
                    meta.update(article_publication=subset,current_usable=bool(current_ids) or (subset['current_usable'] and subset['confirmed_empty'] and not meta.get('selected_record_ids')))
                    subset['current_usable']=meta['current_usable']
                    meta['retained_from_previous_attempt']=not same_content or not ((status.get('coverage',{}).get('issues') or {}).get('article_publication') or {}).get('current_usable',False)
                    meta['current_validity']=dict(cov[name],input_current_usable=cov[name]['current_usable'],
                        current_usable=meta['current_usable'],state=('empty' if subset['confirmed_empty'] else 'available') if meta['current_usable'] else 'partial',article_publication=subset)
                    scoped_packet['records'] = article_publication.project_records(scoped_packet['records'],subset)
                    scoped_packet['records'] = [r for r in scoped_packet['records'] if r['id'] in current_ids]
                    selected_sources={sid for r in scoped_packet['records'] for sid in r['source_ids']}
                    scoped_packet['sources']=[s for s in scoped_packet['sources'] if s['id'] in selected_sources]
                scoped_packet.update(publication=meta, current_usable=meta['current_usable'])
                # Keep linked issue/source versions from this generation, never another scope's.
                publications[name] = meta
                if not scope or scope == name:
                    scope_snapshots[name] = scoped_packet
        if scope and not snapshot_id and scope in scope_snapshots:
            packet = scope_snapshots[scope]
        if packet:
            issue_cov=(packet.get('coverage') or {}).get('issues') or {}
            subset=issue_cov.get('article_publication') or (status.get('coverage',{}).get('issues') or {}).get('article_publication')
            if not (scope=='issues' and not snapshot_id and scope in scope_snapshots):
                packet['records']=article_publication.project_records(packet['records'],subset)
            if not snapshot_id:
                # Current API never leaks excluded issue records via the full-snapshot fallback.
                selected_issues={r['id']:r for r in (scope_snapshots.get('issues',{}).get('records',[]) if scope in (None,'issues') else [])}
                prior_ids={r['id'] for r in packet['records']}
                packet['records']=[selected_issues.get(r['id'],r) for r in packet['records'] if r['scope']!='issues' or r['id'] in selected_issues] + [r for rid,r in selected_issues.items() if rid not in prior_ids]
                allowed={sid for r in packet['records'] for sid in r['source_ids']}
                all_sources={s['id']:s for s in packet.get('sources',[])}
                all_sources.update({s['id']:s for s in scope_snapshots.get('issues',{}).get('sources',[])})
                packet['sources']=[s for sid,s in all_sources.items() if sid in allowed]
        return {'status': status, 'snapshot': packet, 'history': history, 'corrections': corrections, 'provenance': provenance,
                'scope_publications': publications, 'scope_snapshots': scope_snapshots,
                'latest_attempt_snapshot_id': status.get('snapshot_id')}
    finally:
        conn.close()


def add_correction(store, target, note, author):
    if not isinstance(note, str) or not note.strip() or len(note) > 1600 or not author or len(author) > 100:
        raise ValueError('invalid_correction')
    conn = connect(store)
    try:
        conn.execute('BEGIN IMMEDIATE')
        if not conn.execute('SELECT 1 FROM revisions WHERE entity_id=?', (target,)).fetchone():
            raise ValueError('unknown_target')
        conn.execute('INSERT INTO corrections(target_id,recorded_at,author,note) VALUES(?,?,?,?)', (target, now(), author, note.strip()))
        conn.execute('COMMIT')
    finally:
        conn.close()
