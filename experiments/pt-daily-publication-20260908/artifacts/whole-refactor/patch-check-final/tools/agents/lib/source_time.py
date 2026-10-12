"""Source precision and current validity; never a recommendation gate.

No holiday inference, network, local-date market inference or synthetic fallback.
Calendar evidence must cover as_of and contain explicit aware session boundaries.
"""
from datetime import date, datetime, timezone
import hashlib
import json
import math
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

VERSION = 'source_time.v1'


def instant(value):
    try:
        parsed = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return parsed.astimezone(timezone.utc) if parsed.tzinfo else None
    except (ValueError, TypeError):
        return None


def precision(value):
    try:
        if isinstance(value, str) and len(value) == 10:
            date.fromisoformat(value)
            return 'date'
    except ValueError:
        pass
    if instant(value):
        clock = re.search(r'[T ]\d{2}:\d{2}(:\d{2})?([.,]\d+)?', value)
        return ('fractional_second' if clock.group(2) else 'second' if clock.group(1) else 'minute') if clock else 'unknown'
    return 'unknown'


def contract(row, *, kind=None, value=None):
    """Compatibility adapter: never substitute fetched/stored time for source."""
    value = row.get('provider_value', value)
    result = {'source_kind': row.get('source_kind') or kind or 'unknown',
            'market': row.get('market'), 'exchange': row.get('exchange'),
            'exchange_timezone': row.get('exchange_timezone'),
            'provider_value': value, 'precision': row.get('precision') or precision(value),
            'trading_date': row.get('trading_date') or (value if precision(value) == 'date' else None),
            'session': row.get('reference_session'), 'session_final': row.get('session_final'),
            'published_at': row.get('published_at'), 'modified_at': row.get('modified_at'),
            'fetched_at': row.get('fetched_at'), 'first_collected_at': row.get('first_seen_at'),
            'source_id': row.get('source_id'), 'source_ref': row.get('url') or row.get('source_ref'),
            'content_hash': row.get('content_hash'), 'supersedes': row.get('supersedes'),
            'validity_contract': row.get('validity_contract')}
    for key, value in result.items():
        if key not in ('session_final', 'validity_contract'):
            result[key] = str(value)[:1600] if isinstance(value, (str, int, float)) else None
    raw_policy = result['validity_contract']
    result['validity_contract'] = {k: raw_policy.get(k) for k in ('version', 'source_ref', 'max_age_seconds')} if isinstance(raw_policy, dict) else None
    result['session_final'] = row.get('session_final') if type(row.get('session_final')) is bool else None
    return result


def completed_session(calendar, market, at):
    if not market:
        return None, 'market_missing'
    if not isinstance(calendar, dict) or not calendar.get('version') or not calendar.get('source_ref'):
        return None, 'calendar_evidence_missing'
    if calendar.get('market') != market or not calendar.get('exchange_timezone'):
        return None, 'calendar_market_conflict'
    try:
        zone = ZoneInfo(calendar['exchange_timezone'])
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        return None, 'calendar_timezone_unknown'
    start, end = instant(calendar.get('coverage_start')), instant(calendar.get('coverage_end'))
    current = instant(at)
    if not current or not start or not end or not start <= current <= end:
        return None, 'calendar_coverage_unknown'
    sessions = calendar.get('sessions')
    if not isinstance(sessions, list) or not sessions:
        return None, 'calendar_sessions_missing'
    completed, prior_close, seen = [], None, set()
    for row in sessions:
        if not isinstance(row, dict):
            return None, 'calendar_session_conflict'
        day = row.get('session')
        opened, closed = instant(row.get('open_utc')), instant(row.get('close_utc'))
        if precision(day) != 'date' or day in seen or not opened or not closed or opened >= closed or (prior_close and opened <= prior_close) or opened.astimezone(zone).date().isoformat() != day:
            return None, 'calendar_session_conflict'
        seen.add(day)
        prior_close = closed
        if closed <= current:
            completed.append(row)
    return (completed[-1], None) if completed else (None, 'completed_session_unknown')


def valid_age_policy(policy):
    return (isinstance(policy, dict)
            and isinstance(policy.get('version'), str) and bool(policy['version'].strip())
            and isinstance(policy.get('source_ref'), str) and bool(policy['source_ref'].strip())
            and type(policy.get('max_age_seconds')) in (int, float)
            and math.isfinite(policy['max_age_seconds']) and policy['max_age_seconds'] >= 0)


def evaluate(source, at, calendar=None, policy=None, intended_use='daily_analysis'):
    current, supplied = instant(at), instant(source.get('provider_value'))
    value, kind = source.get('provider_value'), source.get('source_kind')
    policy = policy if policy is not None else source.get('validity_contract')
    policy = policy if isinstance(policy, dict) else None
    calendar = calendar if isinstance(calendar, dict) else None
    basis = {'schema': VERSION, 'as_of': at, 'source_value': value,
             'precision': source.get('precision') or precision(value), 'intended_use': intended_use,
             'contract_version': (policy or {}).get('version'),
             'calendar_version': (calendar or {}).get('version'),
             'calendar_ref': (calendar or {}).get('source_ref'), 'required_session': None,
             'age_seconds': (current - supplied).total_seconds() if current and supplied else None,
             'recommendation_authority': False, 'cause_status': 'unproven'}

    def result(state, reason):
        return dict(basis, state=state, reason=reason)

    if not current:
        return result('unknown_time', 'as_of_requires_timezone')
    if source.get('precision') and source['precision'] != precision(value):
        return result('unknown_time', 'source_precision_conflict')
    pub, mod, fetched = (instant(source.get(k)) for k in ('published_at', 'modified_at', 'fetched_at'))
    if (supplied and supplied > current) or (mod and mod > current) or (fetched and fetched > current):
        return result('future_time', 'future_source_or_collection')
    if (pub and mod and mod < pub) or (fetched and (mod or supplied) and fetched < (mod or supplied)):
        return result('inconsistent', 'source_collection_order_conflict')
    if kind == 'daily_bar':
        day = source.get('trading_date')
        if precision(value) == 'date' and value != day:
            return result('inconsistent', 'provider_trading_date_conflict')
        if precision(day) != 'date':
            return result('unknown_time', 'trading_date_missing')
        session, reason = completed_session(calendar, source.get('market'), at)
        if reason:
            return result('unknown_time', reason)
        if source.get('exchange_timezone') and source['exchange_timezone'] != calendar['exchange_timezone']:
            return result('unknown_time', 'source_calendar_timezone_conflict')
        if source.get('exchange') and calendar.get('exchange') != source['exchange']:
            return result('unknown_time', 'source_calendar_exchange_conflict')
        basis['required_session'] = session['session']
        if day > session['session']:
            return result('future_time', 'source_session_not_completed')
        if day < session['session']:
            return result('stale', 'missing_latest_completed_session')
        if source.get('session_final') is False:
            return result('unknown_time', 'bar_not_final')
        if intended_use != 'daily_analysis':
            return result('unknown_time', 'daily_context_not_intraday_quote')
        return result('fresh', 'matches_explicit_completed_session')
    if kind not in ('intraday_price', 'article'):
        return result('unknown_time', 'source_kind_unknown')
    if not supplied:
        return result('unknown_time', 'precise_provider_time_missing')
    if kind == 'intraday_price' and basis['precision'] not in ('second', 'fractional_second'):
        return result('unknown_time', 'provider_time_precision_insufficient')
    if kind == 'intraday_price' and not source.get('market'):
        return result('unknown_time', 'market_missing')
    if not valid_age_policy(policy):
        return result('unknown_time', 'provider_age_contract_missing')
    if basis['age_seconds'] > policy['max_age_seconds']:
        return result('stale', 'background_only' if kind == 'article' else 'provider_quote_expired')
    return result('fresh', 'within_explicit_age_contract')


def policy_fingerprint(policy):
    return hashlib.sha256(json.dumps(policy, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
