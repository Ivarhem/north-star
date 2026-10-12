#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, re, sqlite3, sys, time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from app.config import get_settings
from app.database import init_db, latest_artifact, latest_financial_quality, list_strategy_registry, list_universe_members, latest_investor_flow_for_symbol, save_recommendation_run
from tools.agents.lib.agent_contract import generation_identity, attach_contract
from app.symbols import display_name
from tools.agents.lib.market_scope import filter_logics, filter_symbols, parse_markets, scope_summary
from tools.agents.lib.pipeline_context_contracts import compact_recommendation_item, compact_value
from tools.agents.lib.fx import normalize_trade_price
from tools.agents.lib.recommendation_history_payload import decode_recommendation_payload, encode_recommendation_payload, recommendation_payload_storage_stats

HORIZON_DAYS = 20
TARGET_RETURN_ADJUSTMENT_PCT_POINTS = 1.5  # fallback target-return parameter haircut, paper research only
TARGET_RETURN_PARAMETER_META_PATH = Path('/tmp/target_return_adjustment_evaluator_latest.json')

MANUAL_THEME_REALITY_RISKS = {
    '002990.KS': {'name': '금호건설', 'penalty': 12.0, 'flags': ['theme_overheat', 'regional_cluster_reality_risk', 'small_account_attention'], 'reason': '호남 반도체 클러스터 기대감은 실제 입지/인프라 현실성 검증 전까지 과열 테마로 취급'},
    '002995.KS': {'name': '금호건설우', 'penalty': 18.0, 'flags': ['theme_overheat', 'preferred_share_low_float', 'regional_cluster_reality_risk'], 'reason': '우선주/저유동성 테마 과열 및 호남 반도체 클러스터 현실성 리스크'},
    '001210.KS': {'name': '금호전기', 'penalty': 16.0, 'flags': ['theme_overheat', 'name_association_risk', 'weak_direct_beneficiary_link'], 'reason': '직접 수혜 검증보다 금호 명칭/지역 테마 수급이 앞선 과열 가능성'},
    '091590.KS': {'name': '남화토건', 'penalty': 12.0, 'flags': ['theme_overheat', 'regional_cluster_reality_risk'], 'reason': '호남 반도체 클러스터 기대감은 실제 입지/인프라 현실성 검증 전까지 과열 테마로 취급'},
    '111710.KQ': {'name': '남화산업', 'penalty': 14.0, 'flags': ['theme_overheat', 'regional_cluster_reality_risk', 'weak_direct_beneficiary_link'], 'reason': '호남 연고/테마 수급 급등은 직접 수혜 검증 전까지 손실 위험이 큰 과열로 취급'},
    '037710.KS': {'name': '광주신세계', 'penalty': 10.0, 'flags': ['theme_overheat', 'regional_cluster_reality_risk', 'weak_direct_beneficiary_link'], 'reason': '지역 연상 테마 수급은 직접 반도체 클러스터 수혜 검증 전까지 과열 리스크로 취급'},
}


def manual_theme_reality_risk(symbol: str, name: str | None = None, technical_context: dict | None = None) -> dict:
    risk = MANUAL_THEME_REALITY_RISKS.get(symbol)
    clean_name = name or display_name(symbol)
    if not risk and any(token in clean_name for token in ('금호', '남화', '광주신세계')):
        risk = {'name': clean_name, 'penalty': 8.0, 'flags': ['theme_overheat', 'manual_name_association_review'], 'reason': '금호/남화/광주 지역·명칭 연상 테마는 직접 수혜 검증 전까지 수급 단계별로 보수 평가'}
    if not risk:
        return {'applied': False, 'penalty': 0.0, 'flags': [], 'reason': None}
    tech = technical_context or {}
    ret5 = tech.get('return_5d_pct')
    ret20 = tech.get('return_20d_pct')
    near_high = tech.get('near_20d_high_pct')
    volume_surge = tech.get('volume_surge_vs_20d')
    try: ret5 = float(ret5) if ret5 is not None else None
    except Exception: ret5 = None
    try: ret20 = float(ret20) if ret20 is not None else None
    except Exception: ret20 = None
    try: near_high = float(near_high) if near_high is not None else None
    except Exception: near_high = None
    try: volume_surge = float(volume_surge) if volume_surge is not None else None
    except Exception: volume_surge = None
    flags = list(risk.get('flags') or [])
    base_penalty = float(risk.get('penalty') or 0)
    stage = 'theme_reality_risk_watch'
    penalty = base_penalty
    if (
        (ret5 is not None and ret5 >= 18)
        or (ret20 is not None and ret20 >= 45)
        or ((near_high is not None and near_high >= -2) and (volume_surge is not None and volume_surge >= 2.5))
    ):
        stage = 'late_theme_chase_risk'
        penalty = max(base_penalty, base_penalty + 4.0)
        flags.append('late_theme_chase_risk')
    elif (
        (ret5 is not None and 3 <= ret5 < 15)
        and (volume_surge is not None and volume_surge >= 1.5)
        and not ((near_high is not None and near_high >= -1) and (ret20 is not None and ret20 >= 30))
    ):
        stage = 'early_theme_momentum_allowed'
        penalty = min(base_penalty, 3.0)
        flags.append('early_theme_momentum_allowed')
    return {
        'applied': True,
        'penalty': round(float(penalty), 2),
        'base_penalty': base_penalty,
        'stage': stage,
        'flags': flags,
        'reason': risk.get('reason'),
        'name': risk.get('name') or clean_name,
        'technical_snapshot': {'return_5d_pct': ret5, 'return_20d_pct': ret20, 'near_20d_high_pct': near_high, 'volume_surge_vs_20d': volume_surge},
        'policy': 'manual_theme_reality_risk_overlay_v2_stage_aware_no_blanket_ban',
    }

def load_aftermarket_calibration_policy() -> dict:
    for path in (Path('/tmp/aftermarket_calibration_policy_latest.json'), ROOT / 'static' / 'aftermarket_calibration_policy_latest.json'):
        try:
            packet = json.loads(path.read_text(encoding='utf-8'))
            if isinstance(packet, dict):
                return packet
        except Exception:
            continue
    return {}


def aftermarket_recovery_overlay(market: str, fund_style: str, weak_clusters: list[dict], positive_cohorts: list[dict]) -> dict:
    """Convert completed stop-hit cohorts into a conservative paper-only score guard."""
    weak = []
    for cluster in weak_clusters or []:
        if cluster.get('market') != market:
            continue
        if cluster.get('fund_style') not in (fund_style, 'unknown') and fund_style != 'unknown':
            continue
        try:
            n = int(cluster.get('n') or 0)
            stop_hit = int(cluster.get('stop_hit') or 0)
            avg_excess = float(cluster.get('avg_excess_pct') or 0)
        except Exception:
            continue
        if n >= 4 and stop_hit >= max(3, int(n * 0.75)) and avg_excess <= 0:
            weak.append(cluster)
    positive = []
    for cohort in positive_cohorts or []:
        if cohort.get('market') != market:
            continue
        if cohort.get('fund_style') not in (fund_style, 'unknown') and fund_style != 'unknown':
            continue
        try:
            n = int(cohort.get('n') or 0)
            avg_excess = float(cohort.get('avg_excess_pct') or 0)
            target_hit = int(cohort.get('target_hit') or 0)
        except Exception:
            continue
        if n >= 3 and avg_excess > 0 and target_hit > 0:
            positive.append(cohort)
    if not weak:
        return {'applied': False, 'penalty': 0.0, 'downgrade_to_watch': False, 'reason': None}
    worst = sorted(weak, key=lambda c: (float(c.get('avg_excess_pct') or 0), -int(c.get('stop_hit') or 0)))[0]
    weak_stop_count = sum(int(c.get('stop_hit') or 0) for c in weak)
    positive_target_count = sum(int(c.get('target_hit') or 0) for c in positive)
    penalty = min(14.0, 5.0 + weak_stop_count * 0.8)
    downgrade = positive_target_count == 0 or float(worst.get('avg_excess_pct') or 0) <= -5
    return {
        'applied': True,
        'penalty': round(penalty, 2),
        'downgrade_to_watch': bool(downgrade),
        'reason': 'recent_20d_stop_hit_cluster_for_fund_style',
        'weak_cluster_count': len(weak),
        'positive_cohort_count': len(positive),
        'weak_stop_count': weak_stop_count,
        'positive_target_count': positive_target_count,
        'worst_cluster': worst,
        'policy': 'paper_only_aftermarket_recovery_overlay_v1_no_order_authority',
    }


def load_target_return_parameter_policy() -> dict:
    fallback = {
        'adjustment_pct_points': -TARGET_RETURN_ADJUSTMENT_PCT_POINTS,
        'source': 'fallback_default',
        'decision': 'fallback_default',
        'basis': 'default_until_target_return_parameter_meta_has_completed_samples',
    }
    try:
        packet = json.loads(TARGET_RETURN_PARAMETER_META_PATH.read_text(encoding='utf-8'))
    except Exception:
        return fallback
    decision = packet.get('meta_decision') or {}
    selected = decision.get('selected_adjustment_pct_points')
    # Only consume the meta agent when it explicitly has enough outcome evidence.
    if decision.get('decision') not in ('keep_current', 'test_or_promote_parameter_arm') or selected is None:
        return {**fallback, 'source': 'meta_hold_fallback', 'meta_decision': decision.get('decision'), 'meta_run_at': packet.get('run_at')}
    try:
        selected = float(selected)
    except Exception:
        return fallback
    return {
        'adjustment_pct_points': selected,
        'source': 'target_return_parameter_meta_evaluator',
        'decision': decision.get('decision'),
        'basis': decision.get('reason'),
        'meta_run_at': packet.get('run_at'),
        'candidate_adjustments': decision.get('candidate_adjustments') or [],
    }

def load_strategy_context_router() -> dict:
    try:
        return json.loads(Path('/tmp/strategy_context_router_latest.json').read_text(encoding='utf-8'))
    except Exception:
        return {}

def router_row_for(logic: str, router: dict) -> dict:
    return ((router.get('by_logic') or {}).get(logic) or {}) if isinstance(router, dict) else {}

def market_regime_label_from(market_return_20d, market_context: dict | None = None) -> str:
    try:
        value = float(market_return_20d)
    except Exception:
        value = None
    ctx = market_context or {}
    tags = {str(x).lower() for x in (ctx.get('source_tags') or ctx.get('tags') or [])}
    risk_text = json.dumps(ctx, ensure_ascii=False).lower()[:3000] if ctx else ''
    if value is not None:
        if value >= 5:
            return 'risk_on'
        if value <= -5:
            return 'risk_off'
        if -1 <= value <= 1:
            return 'flat_chop'
        return 'moderate_up' if value > 0 else 'moderate_down'
    if any('risk_off' in x for x in tags) or 'risk_off' in risk_text or '약세' in risk_text:
        return 'risk_off'
    if any('risk_on' in x for x in tags) or 'risk_on' in risk_text or '강세' in risk_text:
        return 'risk_on'
    return 'unknown'

def fund_style_label(fund_rec: dict | None, fund_style_consensus: dict | None = None) -> str:
    fund_rec = fund_rec or {}
    styles = fund_rec.get('supporting_fund_styles') or fund_rec.get('fund_styles') or fund_style_consensus or {}
    if isinstance(styles, dict) and styles:
        return str(max(styles.items(), key=lambda kv: float(kv[1] or 0))[0])
    best = fund_rec.get('best_supporting_fund') or {}
    if best.get('style'):
        return str(best.get('style'))
    return 'unknown'

def strategy_family_label(top_signals: list[dict]) -> str:
    for sig in top_signals or []:
        router = sig.get('strategy_context_router') or {}
        if router.get('family'):
            return str(router.get('family'))
        if sig.get('indicator_family'):
            return str(sig.get('indicator_family'))
        meta = sig.get('indicator_meta') or {}
        if meta.get('indicator_family'):
            return str(meta.get('indicator_family'))
    return 'unknown'

def alpha_score_components_for(confidence, symbol_return_20d, market_return_20d, fund_style: str, strategy_family: str, regime_label: str, top_signals: list[dict], fund_rec: dict | None = None) -> dict:
    try:
        rel = round(float(symbol_return_20d) - float(market_return_20d), 2)
    except Exception:
        rel = None
    router_scores = []
    for sig in top_signals or []:
        rr = sig.get('strategy_context_router') or {}
        if rr.get('router_score') is not None:
            try: router_scores.append(float(rr.get('router_score')))
            except Exception: pass
    buy_funds = (fund_rec or {}).get('buy_fund_count')
    return {
        'policy': 'alpha_observation_components_v1_no_trade_authority',
        'consensus_score': confidence,
        'market_regime_label': regime_label,
        'fund_style': fund_style,
        'strategy_family': strategy_family,
        'symbol_relative_strength_20d_pct': rel,
        'market_return_20d_pct': market_return_20d,
        'symbol_return_20d_pct': symbol_return_20d,
        'router_score_avg': round(sum(router_scores)/len(router_scores), 2) if router_scores else None,
        'fund_buy_count': buy_funds,
        'meaning': 'separate evidence/consensus score from observed alpha context so outcome ledger can learn regime/style fit',
    }

def load_fund_consensus() -> dict:
    try:
        return json.loads(Path('/tmp/fund_consensus_latest.json').read_text(encoding='utf-8'))
    except Exception:
        return {}


def load_fund_recommendation_consensus() -> dict:
    try:
        return json.loads(Path('/tmp/fund_recommendation_consensus_latest.json').read_text(encoding='utf-8'))
    except Exception:
        return {}


def _load_kis_packet(path: str) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except Exception:
        return {}

def _kis_item_for_symbol(packet: dict, symbol: str) -> dict:
    if not isinstance(packet, dict):
        return {}
    for row in packet.get('items') or []:
        if str(row.get('symbol') or '').upper() == symbol.upper():
            return row
    return {}

def kis_market_context_for_symbol(symbol: str) -> dict:
    quote = _kis_item_for_symbol(_load_kis_packet('/tmp/kis_quote_reference_latest.json'), symbol)
    flow = _kis_item_for_symbol(_load_kis_packet('/tmp/kis_flow_context_latest.json'), symbol)
    opinion = _kis_item_for_symbol(_load_kis_packet('/tmp/kis_sellside_opinion_latest.json'), symbol)
    risk = _kis_item_for_symbol(_load_kis_packet('/tmp/kis_risk_context_latest.json'), symbol)
    context = {
        'quote_reference': quote,
        'flow_context': flow,
        'sellside_opinion': opinion,
        'risk_context': risk,
        'authority': 'external_read_only_context_no_direct_recommendation',
    }
    return {k: v for k, v in context.items() if v or k == 'authority'}

def kis_context_summary(context: dict) -> list[str]:
    notes=[]
    quote=context.get('quote_reference') or {}
    if quote.get('reference_close') and quote.get('reference_session'):
        notes.append(f"KIS 기준가 {quote.get('reference_close')} · {quote.get('reference_session')}")
    opinion=context.get('sellside_opinion') or {}
    if opinion.get('opinions'):
        notes.append(f"KIS 외부 투자의견 {len(opinion.get('opinions') or [])}건 · 검증/상충 context")
    flow=context.get('flow_context') or {}
    if flow.get('contexts'):
        notes.append(f"KIS 수급 context {len(flow.get('contexts') or [])}종 · 직접 추천권한 없음")
    risk=context.get('risk_context') or {}
    if risk.get('contexts'):
        notes.append(f"KIS 리스크 context {len(risk.get('contexts') or [])}종 · caution 전용")
    return notes

def load_committee_fund_universe() -> dict:
    try:
        return json.loads(Path('/tmp/committee_fund_universe_latest.json').read_text(encoding='utf-8'))
    except Exception:
        return {}

def committee_fund_universe_for_symbol(symbol: str, packet: dict) -> dict:
    for row in (packet.get('items') or []):
        if row.get('symbol') == symbol:
            return row
    return {}

def committee_fund_universe_seed_rows(limit: int = 40) -> list[dict]:
    packet = load_committee_fund_universe()
    rows = sorted(
        [r for r in (packet.get('items') or []) if r.get('symbol')],
        key=lambda r: (float(r.get('committee_universe_score') or 0), len(r.get('strong_committees') or []), int(r.get('buy_fund_count') or 0)),
        reverse=True,
    )
    out=[]
    for idx, row in enumerate(rows[:limit], start=1):
        enriched=dict(row)
        enriched['committee_fund_universe_rank']=idx
        out.append(enriched)
    return out

def committee_fund_universe_seed_symbols(limit: int = 40) -> list[str]:
    return [str(r.get('symbol')) for r in committee_fund_universe_seed_rows(limit)]

def fund_recommendation_consensus_for_symbol(symbol: str, packet: dict) -> dict:
    for row in (packet.get('items') or []):
        if row.get('symbol') == symbol:
            return row
    return {}

def fund_recommendation_seed_rows(limit: int = 30) -> list[dict]:
    packet = load_fund_recommendation_consensus()
    rows = sorted(
        [r for r in (packet.get('items') or []) if r.get('symbol')],
        key=lambda r: (float(r.get('weighted_score') or 0), int(r.get('buy_fund_count') or 0)),
        reverse=True,
    )
    out = []
    for idx, row in enumerate(rows[:limit], start=1):
        enriched = dict(row)
        enriched['fund_recommendation_rank'] = idx
        out.append(enriched)
    return out

def fund_recommendation_seed_symbols(limit: int = 30) -> list[str]:
    return [str(r.get('symbol')) for r in fund_recommendation_seed_rows(limit)]

def fund_consensus_seed_rows(limit: int = 30) -> list[dict]:
    packet = load_fund_consensus()
    rows = sorted(
        [r for r in (packet.get('symbol_consensus') or []) if r.get('symbol')],
        key=lambda r: (float(r.get('weighted_score') or 0), int(r.get('votes') or r.get('vote_count') or 0)),
        reverse=True,
    )
    out = []
    for idx, row in enumerate(rows[:limit], start=1):
        enriched = dict(row)
        enriched['fund_consensus_rank'] = idx
        enriched['candidate_generation'] = enriched.get('candidate_generation') or 'fund_symbol_consensus_from_mature_top_funds'
        out.append(enriched)
    return out

def fund_consensus_seed_symbols(limit: int = 30) -> list[str]:
    return [str(r.get('symbol')) for r in fund_consensus_seed_rows(limit)]

def fund_recommendation_priority(symbol: str, limit: int = 40) -> dict:
    committee_packet = load_committee_fund_universe()
    committee_row = committee_fund_universe_for_symbol(symbol, committee_packet)
    for row in fund_recommendation_seed_rows(limit):
        if row.get('symbol') == symbol:
            weighted = float(row.get('weighted_score') or 0)
            buys = int(row.get('buy_fund_count') or 0)
            capped_funds = row.get('risk_capped_funds') or []
            return {
                'rank': int(row.get('fund_recommendation_rank') or 999),
                'weighted_score': weighted,
                'buy_fund_count': buys,
                'risk_capped_fund_count': len(capped_funds),
                'risk_capped_funds': capped_funds,
                'allocation_guardrail': {
                    'policy': row.get('risk_guardrail_policy') or 'fund risk findings cap consensus weight only',
                    'risk_capped_funds': capped_funds,
                    'cap_applied': bool(capped_funds),
                },
                'priority_score': round(weighted + buys * 2.0, 2),
                'primary_review_candidate': True,
                'committee_fund_universe': committee_row,
                'committee_universe_score': committee_row.get('committee_universe_score'),
                'committee_support_vector': committee_row.get('committee_support_vector') or {},
                'committee_support_kind': committee_row.get('committee_support_kind'),
                'policy': 'committee_fund_universe_primary_then_fund_consensus_committee_reviewed_with_risk_caps',
            }
    return {
        'rank': 999,
        'weighted_score': 0.0,
        'buy_fund_count': 0,
        'priority_score': 0.0,
        'primary_review_candidate': False,
        'policy': 'non_fund_consensus_candidate',
    }

def fund_recommendation_score_boost(row: dict) -> float:
    if not row:
        return 0.0
    support = row.get('support_age_quality') or {}
    if row.get('fund_seed_authority') != 'admitted' or support.get('all_support_admitted') is not True:
        return 0.0
    weighted = float(row.get('weighted_score') or 0)
    buys = int(row.get('buy_fund_count') or 0)
    # Champion-fund consensus should affect ranking, but cannot bypass disclosure,
    # audit, risk, or committee gates.
    return round(min(16.0, weighted * 0.10 + min(6.0, buys * 0.45)), 2)

def load_fund_performance_evaluator() -> dict:
    try:
        return json.loads(Path('/tmp/fund_performance_evaluator_latest.json').read_text(encoding='utf-8'))
    except Exception:
        return {}

def median_float(values: list) -> float | None:
    vals = sorted(float(v) for v in values if v is not None)
    if not vals:
        return None
    mid = len(vals) // 2
    if len(vals) % 2:
        return round(vals[mid], 2)
    return round((vals[mid - 1] + vals[mid]) / 2, 2)

def fund_price_consensus_for_symbol(symbol: str, fund_rec: dict, perf_packet: dict, close: float | None) -> dict:
    if not fund_rec:
        return {}
    if fund_rec.get('fund_seed_authority') != 'admitted':
        return {
            'policy': 'nonadmitted_fund_price_context_has_no_target_or_stop_authority',
            'source': 'fund_recommendation_consensus',
            'authority': 'watch_only_zero_authority',
            'target_authority': False,
            'asof_date': fund_rec.get('asof_date'),
        }
    participant_ids = set(fund_rec.get('participating_funds') or [])
    buy_prices = [d.get('buy_price') for d in (fund_rec.get('fund_details') or []) if d.get('buy_price') is not None]
    entries = []
    targets = []
    runner_targets = []
    stretch_targets = []
    aggressive_profiles = []
    stops = []
    matched_funds = []
    for fund in (perf_packet.get('evaluations') or []):
        if participant_ids and fund.get('id') not in participant_ids:
            continue
        for holding in (fund.get('holdings') or []):
            if holding.get('symbol') != symbol:
                continue
            matched_funds.append(fund.get('id'))
            entries.append(holding.get('entry_price'))
            targets.append(holding.get('target'))
            if holding.get('runner_target') is not None:
                runner_targets.append(holding.get('runner_target'))
            if holding.get('stretch_target') is not None:
                stretch_targets.append(holding.get('stretch_target'))
            if holding.get('aggressive_target_profile'):
                aggressive_profiles.append(holding.get('aggressive_target_profile'))
            stops.append(holding.get('stop'))
    latest_buy = median_float(buy_prices)
    entry = latest_buy if latest_buy is not None else median_float(entries)
    target = median_float(targets)
    stop = median_float(stops)
    runner_target = median_float(runner_targets)
    stretch_target = median_float(stretch_targets)
    out = {
        'policy': 'champion_paper_fund_price_consensus_first_then_committee_review',
        'source': 'fund_recommendation_consensus_plus_fund_performance_evaluator_holdings',
        'asof_date': fund_rec.get('asof_date'),
        'buy_fund_count': int(fund_rec.get('buy_fund_count') or 0),
        'weighted_score': fund_rec.get('weighted_score'),
        'matched_holding_count': len(targets),
        'matched_funds': sorted({x for x in matched_funds if x})[:20],
        'latest_buy_price_median': latest_buy,
        'entry_price_median': median_float(entries),
        'entry_anchor_price': entry,
        'target_median': target,
        'runner_target_median': runner_target,
        'stretch_target_median': stretch_target,
        'aggressive_target_profiles': aggressive_profiles[:8],
        'stop_median': stop,
    }
    if close:
        out.update({
            'entry_anchor_vs_analysis_pct': pct(entry, close) if entry else None,
            'target_upside_pct': pct(target, close) if target else None,
            'runner_target_upside_pct': pct(runner_target, close) if runner_target else None,
            'stretch_target_upside_pct': pct(stretch_target, close) if stretch_target else None,
            'stop_downside_pct': pct(stop, close) if stop else None,
            'fund_stop_breached': bool(stop and float(close) <= float(stop)),
            'fund_entry_anchor_above_analysis': bool(entry and float(entry) > float(close)),
        })
    return out

def apply_fund_price_consensus(close: float, target_1: float, target_2: float, target_3: float, stop_reference: float, fund_price: dict) -> tuple[float, float, float, float, dict]:
    if not close or not fund_price:
        return target_1, target_2, target_3, stop_reference, {'applied': False, 'reason': 'no_fund_price_consensus'}
    if fund_price.get('fund_stop_breached'):
        return target_1, target_2, target_3, stop_reference, {
            'applied': False,
            'reason': 'fund_consensus_stop_already_breached',
            'policy': 'stale_or_invalidated_fund_price_consensus_visible_but_not_used_for_targets',
            'fund_price_consensus': fund_price,
        }
    fund_target = fund_price.get('target_median')
    fund_runner_target = fund_price.get('runner_target_median')
    fund_stretch_target = fund_price.get('stretch_target_median')
    fund_stop = fund_price.get('stop_median')
    adjustments = []
    if fund_target and float(fund_target) > float(close):
        fund_upside = max((float(fund_target) / float(close) - 1) * 100, 0.0)
        first_upside = min(fund_upside, max(min(2.0, fund_upside), min(fund_upside * 0.55, 8.0)))
        old = (target_1, target_2, target_3)
        target_1 = round(float(close) * (1 + first_upside / 100), 2)
        target_2 = round(float(fund_target), 2)
        target_3 = round(max(float(target_3 or 0), float(fund_target)), 2)
        adjustments.append({'field': 'targets', 'old': old, 'new': (target_1, target_2, target_3), 'fund_target_upside_pct': round(fund_upside, 2), 'first_take_profit_upside_pct': round(first_upside, 2)})
    stretch_candidates=[float(x) for x in (fund_runner_target, fund_stretch_target) if x and float(x) > float(close)]
    if stretch_candidates:
        old_target_3=target_3
        target_3=round(max(float(target_3 or 0), max(stretch_candidates)), 2)
        if target_3 != old_target_3:
            adjustments.append({'field':'target_3_runner_scenario','old':old_target_3,'new':target_3,'policy':'aggressive_fund_runner_target_can_raise_final_target_only_not_entry_or_first_take_profit','runner_target_median':fund_runner_target,'stretch_target_median':fund_stretch_target})
    if fund_stop and float(fund_stop) < float(close):
        old_stop = stop_reference
        stop_reference = round(float(fund_stop), 2)
        adjustments.append({
            'field': 'stop_reference',
            'old': old_stop,
            'new': stop_reference,
            'fund_stop_downside_pct': round((float(fund_stop) / float(close) - 1) * 100, 2),
        })
    return target_1, target_2, target_3, stop_reference, {
        'applied': bool(adjustments),
        'policy': 'fund_price_consensus_sets_entry_anchor_final_target_and_stop_without_bypassing_gates; aggressive runner target may raise target_3 only',
        'adjustments': adjustments,
        'fund_price_consensus': fund_price,
    }

def load_audit_market_reality() -> dict:
    def market_of_local(sym: str) -> str:
        return 'KR' if str(sym or '').endswith(('.KS','.KQ')) else 'US'
    def metric(rows: list[dict]) -> dict:
        if not rows:
            return {'samples': 0}
        excess=[float(x.get('excess_return_pct')) for x in rows if x.get('excess_return_pct') is not None]
        final=[float(x.get('final_return_pct')) for x in rows if x.get('final_return_pct') is not None]
        bench=[float(x.get('benchmark_return_pct')) for x in rows if x.get('benchmark_return_pct') is not None]
        excess_sorted=sorted(excess)
        return {
            'samples': len(rows),
            'audited_count': len(rows),
            'candidate_buy_zone_count': sum(1 for x in rows if x.get('action') == 'candidate_buy_zone'),
            'avg_final_return_pct': round(sum(final)/len(final), 2) if final else None,
            'avg_benchmark_return_pct': round(sum(bench)/len(bench), 2) if bench else None,
            'avg_excess_return_pct': round(sum(excess)/len(excess), 2) if excess else None,
            'excess_win_rate_pct': round(sum(1 for x in excess if x > 0)/len(excess)*100, 2) if excess else None,
            'p10_excess_return_pct': round(excess_sorted[max(0, int(len(excess_sorted)*0.1)-1)], 2) if excess_sorted else None,
            'interpretation': 'full_audit_all_watch_and_candidate_rows_not_selected_recommendation_subset',
        }
    for path in ('/tmp/recommendation_audit_full_latest.json', '/tmp/recommendation_audit_latest.json'):
        try:
            packet=json.loads(Path(path).read_text(encoding='utf-8'))
            reality=(packet.get('summary') or {}).get('market_reality') or {}
            if reality:
                return reality
            rows=[x for x in (packet.get('items') or []) if x.get('status') == 'audited']
            if rows:
                return {market: metric([x for x in rows if (x.get('market') or market_of_local(x.get('symbol'))) == market]) for market in ('KR','US')}
        except Exception:
            continue
    return {}

def market_reality_for_symbol(symbol: str, packet: dict) -> dict:
    market='KR' if str(symbol).endswith(('.KS','.KQ')) else 'US'
    return (packet or {}).get(market) or {}

def fund_consensus_for_symbol(symbol: str, packet: dict) -> dict:
    rows = sorted(
        [r for r in (packet.get('symbol_consensus') or []) if r.get('symbol')],
        key=lambda r: (float(r.get('weighted_score') or 0), int(r.get('votes') or r.get('vote_count') or 0)),
        reverse=True,
    )
    for idx, row in enumerate(rows, start=1):
        if row.get('symbol') == symbol:
            enriched = dict(row)
            enriched['fund_consensus_rank'] = idx
            return enriched
    return {}


def fund_style_context_alignment(router_family: str | None, regime: str | None, styles: dict | None) -> dict:
    """Score fund consensus only when its style agrees with the active regime/router.

    Fund votes are useful, but a mean-reversion fund cluster should not heavily
    boost breakout/trend recommendations during a risk-on regime unless the
    strategy family itself is mean-reversion/range-oriented.
    """
    styles=styles or {}
    router_family=router_family or 'general'
    regime=regime or 'unknown'
    preferred_by_regime={
        'risk_on_or_strong': {'trend_strength','breakout_volume'},
        'risk_off_or_weak': {'mean_reversion','range_grid'},
    }.get(regime, {'trend_strength','breakout_volume','mean_reversion','range_grid'})
    family_to_style={
        'trend_strength': ['trend','volume_surge'],
        'breakout_volume': ['breakout','volume_surge'],
        'mean_reversion': ['mean_reversion'],
        'range_grid': ['balanced','mean_reversion'],
        'general': ['balanced'],
    }
    keys=family_to_style.get(router_family, ['balanced'])
    raw=sum(float(styles.get(k) or 0) for k in keys)
    aligned=router_family in preferred_by_regime or router_family == 'general'
    if aligned:
        multiplier=1.0
        cap=6.0
    else:
        multiplier=0.35
        cap=2.0
    return {
        'router_family': router_family,
        'regime': regime,
        'style_keys': keys,
        'raw_style_score': round(raw,2),
        'aligned_with_regime': aligned,
        'multiplier': multiplier,
        'boost': round(min(cap, raw * multiplier), 2),
        'policy': 'fund_style_consensus_regime_aligned_boost_only',
    }


def action_label(action: str) -> str:
    return {'candidate_buy_zone':'관심 매수 후보','watch':'관망','avoid':'제외'}.get(action, action)

def logic_label(logic: str) -> str:
    if logic == 'fund_recommendation_consensus': return '고수익 paper fund 합의'
    if logic == 'balanced_range_v1': return '균형형 박스권 돌파 전략'
    if logic == 'conservative_range_v1': return '보수형 박스권 돌파 전략'
    if logic.startswith('range_grid_'): return '검증형 그리드 전략'
    if logic.startswith('technical_'): return '데이터 전용 기술지표 전략'
    return logic

def audit_flag_label(flag: str) -> str:
    labels = {
        'no_positive_average_excess': '초과수익 신뢰 낮음',
        'left_tail_excess_risk': '하락 꼬리위험 주의',
        'period_instability': '국면 의존',
        'negative_expected_excess_value': '기대 초과값 약함',
        'weak_success_confidence_interval': '표본 신뢰구간 부족',
        'recent_decay': '최근 성과 둔화',
    }
    return labels.get(str(flag), str(flag).replace('_', ' '))

def has_final_consonant(text: str) -> bool:
    if not text:
        return False
    ch = text[-1]
    code = ord(ch) - 0xAC00
    if 0 <= code <= 11171:
        return code % 28 != 0
    return False


def particle(text: str, pair: str = '은/는') -> str:
    a, b = pair.split('/')
    return a if has_final_consonant(text) else b


def korean_reason(text: str) -> str:
    return (text.replace('60d breakout confirmation', '60일 돌파 확인')
                .replace('20d breakout confirmation', '20일 돌파 확인')
                .replace('60d trend confirmation', '60일 추세 확인')
                .replace('120d trend confirmation', '120일 추세 확인')
                .replace('ma20>ma50>ma120 trend quality', '이동평균 정배열 확인')
                .replace('volume confirmation', '거래량 확인')
                .replace('20d momentum support', '20일 흐름 보조 신호')
                .replace('60d trend support', '60일 흐름 보조 신호')
                .replace('near 120d high / breakout zone', '120일 고점권/돌파 구간')
                .replace('price-state support only; needs validation confirmation', '가격 상태 보조 신호만 있어 추가 검증 필요'))
from tools.agents.recommendation_auditor import LOGICS, benchmark_symbol_for, benchmark_return, logic_config, pct, signal
from tools.agents.lib.corporate_actions import symbol_corporate_action_risk
from tools.agents.lib.indicator_taxonomy import classify_indicator_logic



def _bar_day(value: str):
    try:
        return datetime.fromisoformat(str(value).replace('Z','+00:00')).date()
    except Exception:
        return str(value)[:10]


def analysis_rows_for_recommendation(rows, symbol: str):
    """Use the latest completed daily bar, with after-hours reference when available.

    Historical indicators stay on daily OHLC bars. For the newest stored bar,
    ``rows_for`` may replace close with the current reference close so US names
    can use post-market price as the recommendation anchor when it exists.
    """
    if len(rows) < 2:
        session = rows[-1]['reference_session'] if rows and 'reference_session' in rows[-1].keys() else 'regular'
        return rows, {'analysis_price_policy': 'latest_available_reference_close', 'analysis_price_source': f'{session}_reference_close', 'includes_pre_after_market': session in {'post_market', 'pre_market'}, 'reference_session': session}
    market_tz = ZoneInfo('Asia/Seoul') if symbol.endswith(('.KS', '.KQ')) else ZoneInfo('America/New_York')
    now_local = datetime.now(market_tz)
    today = now_local.date()
    latest_day = _bar_day(rows[-1]['date'])
    if latest_day == today:
        close_buffer_minutes = 15 * 60 + 40 if symbol.endswith(('.KS', '.KQ')) else 16 * 60 + 15
        now_minutes = now_local.hour * 60 + now_local.minute
        if now_minutes >= close_buffer_minutes:
            return rows, {
                'analysis_price_policy': 'today_completed_daily_close_after_market_close_buffer',
                'analysis_price_source': f"{rows[-1]['reference_session'] if 'reference_session' in rows[-1].keys() else 'regular'}_reference_close",
                'includes_pre_after_market': ('reference_session' in rows[-1].keys() and rows[-1]['reference_session'] in {'post_market', 'pre_market'}),
                'reference_session': rows[-1]['reference_session'] if 'reference_session' in rows[-1].keys() else 'regular',
                'market_timezone': str(market_tz),
                'market_close_buffer_minutes': close_buffer_minutes,
            }
        return rows[:-1], {
            'analysis_price_policy': 'previous_completed_daily_close',
            'analysis_price_source': 'regular_reference_close',
            'includes_pre_after_market': False,
            'reference_session': 'regular',
            'excluded_latest_bar_date': rows[-1]['date'],
            'excluded_latest_bar_close': float(rows[-1]['close']),
            'market_timezone': str(market_tz),
        }
    return rows, {'analysis_price_policy': 'latest_completed_reference_close', 'analysis_price_source': f"{rows[-1]['reference_session'] if 'reference_session' in rows[-1].keys() else 'regular'}_reference_close", 'includes_pre_after_market': ('reference_session' in rows[-1].keys() and rows[-1]['reference_session'] in {'post_market', 'pre_market'}), 'reference_session': rows[-1]['reference_session'] if 'reference_session' in rows[-1].keys() else 'regular', 'market_timezone': str(market_tz)}

def rows_for(conn, symbol):
    return conn.execute("""
        SELECT date, open, high, low,
               COALESCE(reference_close, after_hours_close, close) AS close,
               close AS regular_close, after_hours_close,
               COALESCE(reference_session, CASE WHEN after_hours_close IS NOT NULL THEN 'post_market' ELSE 'regular' END) AS reference_session,
               volume
        FROM price_bars
        WHERE symbol=? AND timeframe='1d'
        ORDER BY date ASC
    """, (symbol,)).fetchall()



def technical_risk_context(rows) -> dict:
    if len(rows) < 21:
        return {}
    highs=[float(r['high'] if 'high' in r.keys() and r['high'] is not None else r['close']) for r in rows]
    lows=[float(r['low'] if 'low' in r.keys() and r['low'] is not None else r['close']) for r in rows]
    closes=[float(r['close']) for r in rows]
    vols=[float(r['volume'] or 0) for r in rows]
    trs=[]; plus_dm=[]; minus_dm=[]
    for i in range(1,len(rows)):
        tr=max(highs[i]-lows[i], abs(highs[i]-closes[i-1]), abs(lows[i]-closes[i-1]))
        trs.append(tr)
        up=highs[i]-highs[i-1]; down=lows[i-1]-lows[i]
        plus_dm.append(up if up>down and up>0 else 0)
        minus_dm.append(down if down>up and down>0 else 0)
    atr14=sum(trs[-14:])/14 if len(trs)>=14 else None
    atr_pct=round(atr14/closes[-1]*100,2) if atr14 and closes[-1] else None
    adx14=None
    if len(trs)>=14:
        tr14=sum(trs[-14:]) or 1
        pdi=100*sum(plus_dm[-14:])/tr14
        mdi=100*sum(minus_dm[-14:])/tr14
        dx=100*abs(pdi-mdi)/(pdi+mdi) if (pdi+mdi) else 0
        adx14=round(dx,2)
    obv=0; obv_series=[]
    for i in range(1,len(rows)):
        if closes[i]>closes[i-1]: obv+=vols[i]
        elif closes[i]<closes[i-1]: obv-=vols[i]
        obv_series.append(obv)
    obv_trend=None
    if len(obv_series)>=20:
        obv_trend='rising' if obv_series[-1] > obv_series[-20] else 'falling'
    mf=[]
    for i in range(max(1,len(rows)-14),len(rows)):
        tp=(highs[i]+lows[i]+closes[i])/3
        prev_tp=(highs[i-1]+lows[i-1]+closes[i-1])/3
        mf.append((tp*vols[i], tp>prev_tp))
    pos=sum(v for v,up in mf if up); neg=sum(v for v,up in mf if not up)
    mfi=round(100 - 100/(1+(pos/(neg or 1))),2) if mf else None
    cmf=None
    if len(rows)>=20:
        num=den=0
        for i in range(len(rows)-20,len(rows)):
            hl=highs[i]-lows[i]
            mult=((closes[i]-lows[i])-(highs[i]-closes[i]))/hl if hl else 0
            num += mult*vols[i]; den += vols[i]
        cmf=round(num/(den or 1),3)
    volume_confirm = (obv_trend=='rising') or (cmf is not None and cmf>0.05) or (mfi is not None and 45<=mfi<=80)
    trend_strength = 'strong' if adx14 is not None and adx14>=25 else ('weak' if adx14 is not None and adx14<18 else 'moderate')
    atr_bucket = 'high' if atr_pct is not None and atr_pct>=5 else ('low' if atr_pct is not None and atr_pct<2 else 'normal')
    return_5d_pct=round((closes[-1]/closes[-6]-1)*100,2) if len(closes)>=6 and closes[-6] else None
    return_20d_pct=round((closes[-1]/closes[-21]-1)*100,2) if len(closes)>=21 and closes[-21] else None
    high20=max(highs[-20:]) if len(highs)>=20 else max(highs)
    near_20d_high_pct=round((closes[-1]/high20-1)*100,2) if high20 else None
    avg_vol20=sum(vols[-21:-1])/20 if len(vols)>=21 else (sum(vols[:-1])/max(1,len(vols)-1) if len(vols)>1 else 0)
    volume_surge=round(vols[-1]/avg_vol20,2) if avg_vol20 else None
    overheated = (
        ((return_5d_pct is not None and return_5d_pct >= 8) or (return_20d_pct is not None and return_20d_pct >= 20))
        and (near_20d_high_pct is not None and near_20d_high_pct >= -3)
        and (
            (mfi is not None and mfi >= 78)
            or (volume_surge is not None and volume_surge >= 1.8)
            or atr_bucket == 'high'
        )
    )
    chasing_penalty=0
    if overheated:
        chasing_penalty = 8
        if return_5d_pct is not None and return_5d_pct >= 15: chasing_penalty += 3
        if return_20d_pct is not None and return_20d_pct >= 35: chasing_penalty += 3
        if volume_surge is not None and volume_surge >= 2.5: chasing_penalty += 2
        chasing_penalty=min(chasing_penalty, 14)
    size_hint = 'small' if overheated or atr_bucket=='high' or trend_strength=='weak' else 'normal'
    return {'atr14_pct':atr_pct,'atr_bucket':atr_bucket,'adx14':adx14,'trend_strength':trend_strength,'obv_trend':obv_trend,'cmf20':cmf,'mfi14':mfi,'volume_confirmation':bool(volume_confirm),'position_size_hint_from_indicators':size_hint,'return_5d_pct':return_5d_pct,'return_20d_pct':return_20d_pct,'near_20d_high_pct':near_20d_high_pct,'volume_surge_vs_20d':volume_surge,'overheated_chase_risk':bool(overheated),'chasing_penalty':chasing_penalty}

MATERIAL_MEDIUM_DISCLOSURE_TERMS = ["유상증자", "전환사채", "신주인수권", "소송", "담보", "질권", "반대매매", "대량매도", "처분결정", "자기주식처분", "CB", "BW"]
BENIGN_DISCLOSURE_TERMS = ["최대주주등소유주식변동신고서", "임원ㆍ주요주주특정증권등소유상황보고서", "주식등의대량보유상황보고서", "연결재무제표기준영업(잠정)실적", "현금ㆍ현물배당", "기업설명회", "특수관계인과의내부거래", "특수관계인에대한출자"]


def is_material_medium_disclosure_name(name: str, risk_level: str | None) -> bool:
    compact = (name or '').replace(' ', '')
    if any(term in compact for term in MATERIAL_MEDIUM_DISCLOSURE_TERMS):
        return True
    if any(term.replace(' ', '') in compact for term in BENIGN_DISCLOSURE_TERMS):
        return False
    return risk_level == 'medium' and '기재정정' in compact


def disclosure_penalty(conn, symbol):
    disclosures=conn.execute("SELECT risk_level, report_nm, rcept_dt FROM disclosure_events WHERE symbol=? ORDER BY rcept_dt DESC LIMIT 20",(symbol,)).fetchall()
    high=sum(1 for d in disclosures if d['risk_level']=='high')
    med=sum(1 for d in disclosures if d['risk_level']=='medium' and is_material_medium_disclosure_name(d['report_nm'] or '', d['risk_level']))
    benign_med=sum(1 for d in disclosures if d['risk_level']=='medium' and not is_material_medium_disclosure_name(d['report_nm'] or '', d['risk_level']))
    pos=sum(1 for d in disclosures if d['risk_level']=='positive')
    return {'high':high,'medium':med,'benign_medium':benign_med,'positive':pos}, high*50 + med*10 + min(benign_med, 3)*2 - pos*5



def disclosure_impact_summary(conn, symbol: str) -> dict:
    try:
        rows=conn.execute("SELECT impact_direction,severity,confidence,reason,rcept_no FROM disclosure_impact_assessments WHERE symbol=? ORDER BY assessed_at DESC LIMIT 20",(symbol,)).fetchall()
    except sqlite3.OperationalError:
        return {}
    if not rows:
        return {}
    high=sum(1 for r in rows if r['impact_direction']=='negative' and r['severity']=='high')
    med=sum(1 for r in rows if r['impact_direction']=='negative' and r['severity']=='medium')
    low_neg=sum(1 for r in rows if r['impact_direction']=='negative' and r['severity']=='low')
    pos=sum(1 for r in rows if r['impact_direction']=='positive')
    neutral=sum(1 for r in rows if r['impact_direction']=='neutral')
    return {'high':high,'medium':med,'low_negative':low_neg,'positive':pos,'neutral':neutral,'assessed_count':len(rows),'latest_reason':rows[0]['reason']}

def adjusted_disclosure_medium_count(disclosures: dict) -> int:
    """Impact-aware medium count for recommendation gating.

    Repeated large-cap ownership/correction/administrative filings can create a
    large medium cluster. Once body/impact assessment exists, use high/medium as
    real blockers only when negative impact dominates. Positive/neutral assessed
    items offset medium cluster pressure; raw counts remain visible in UI.
    """
    med=int(disclosures.get('medium') or 0)
    if med <= 0 or int(disclosures.get('high') or 0) > 0:
        return med
    assessed=int(disclosures.get('impact_assessed_count') or 0)
    if assessed <= 0:
        return med
    positive=int(disclosures.get('positive') or 0)
    neutral=int(disclosures.get('impact_neutral') or 0)
    low_neg=int(disclosures.get('impact_low_negative') or 0)
    offset=positive + neutral
    # Body-assessed neutral/positive filings are strong evidence that a raw medium
    # cluster is administrative/repeating rather than a hard risk cluster.
    # low-negative still matters, but should not behave like repeated medium blockers.
    return max(0, med + max(0, low_neg-2)//2 - offset)


def current_market_return(conn, symbol):
    bench=benchmark_symbol_for(symbol)
    rows=conn.execute("SELECT date, close FROM price_bars WHERE symbol=? AND timeframe='1d' ORDER BY date ASC",(bench,)).fetchall()
    if len(rows)<21: return None
    return pct(float(rows[-1]['close']), float(rows[-21]['close']))


def org_profile() -> dict:
    path = Path('configs/org_profile.json')
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        return {'profile': 'balanced_research', 'recommendation': {}}

def recommendation_policy() -> dict:
    profile = org_profile()
    rec = profile.get('recommendation') or {}
    return {
        'profile': profile.get('profile') or 'balanced_research',
        'candidate_threshold': float(rec.get('candidate_threshold', 65)),
        'research_candidate_threshold': float(rec.get('research_candidate_threshold', 72)),
        'research_weighted_consensus_min': float(rec.get('research_weighted_consensus_min', 2.5)),
        'research_excess_win_min': float(rec.get('research_excess_win_min', 50)),
        'allow_aggressive_research_candidate': bool(rec.get('allow_aggressive_research_candidate', False)),
    }


def strategy_weight(strategy: dict) -> float:
    reason=(strategy.get('reason') or '').lower()
    logic=(strategy.get('logic') or '').lower()
    if 'aggressive_research_active' in reason:
        return 0.35
    if 'high_upside_probation' in reason or logic.startswith('aggressive'):
        return 0.45
    if logic.startswith('us_'):
        return 0.55
    if 'probation' in reason:
        return 0.7
    return 1.0


def reliability_label_from_audit(q: dict, samples: int | None = None) -> list[dict]:
    flags=set(q.get('quality_flags') or [])
    axes=q.get('trust_axes') or {}
    role_labels=set(q.get('role_labels') or [])
    qscore=q.get('quality_score')
    try:
        qscore=float(qscore) if qscore is not None else None
    except Exception:
        qscore=None
    sample_count=int(samples or q.get('samples') or 0)
    out=[]
    if (qscore is not None and qscore >= 70 and sample_count >= 30) or 'risk_adjusted_candidate' in role_labels:
        out.append({'code':'reliable_enough','label':'신뢰 가능 구간','kind':'good','description':'현재 표본에서는 fund 선택/추천 보조 근거로 반영 가능합니다.'})
    if 'left_tail_excess_risk' in flags or 'left_tail_risk' in role_labels or float(axes.get('tail_safety') or 100) < 45:
        out.append({'code':'crash_or_left_tail_sensitive','label':'하락장/급락 취약','kind':'warn','description':'좌측 꼬리 손실이 커서 방어형 fund는 낮은 비중 또는 회피가 적절합니다.'})
    if 'negative_expected_excess_value' in flags or 'no_positive_average_excess' in flags or 'weak_excess' in role_labels:
        out.append({'code':'weak_excess_reliability','label':'초과수익 신뢰 낮음','kind':'bad','description':'벤치마크 대비 기대값이 약해 승인보다 연구/관찰 우선입니다.'})
    if 'period_instability' in flags or 'recent_decay' in flags or 'context_sensitive_avoid' in role_labels:
        out.append({'code':'context_dependent','label':'국면 의존','kind':'warn','description':'성과가 특정 기간/국면에 의존하므로 regime/context router와 함께 써야 합니다.'})
    if 'weak_success_confidence_interval' in flags or sample_count < 30 or 'research_only' in role_labels:
        out.append({'code':'thin_or_uncertain_sample','label':'표본/신뢰구간 부족','kind':'warn','description':'성공률 수치보다 샘플 축적과 신뢰구간 개선이 먼저입니다.'})
    if not out:
        out.append({'code':'neutral_watch','label':'중립 관찰','kind':'neutral','description':'치명적 플래그는 제한적이나 강한 신뢰 라벨도 아직 없습니다.'})
    return out


def recommendation_audit_contract(top_signals: list[dict], regime_context: dict | None = None) -> dict:
    labels_by_code={}
    role_labels=set()
    best_uses=[]
    fund_hints=[]
    favorable=[]
    unfavorable=[]
    trust_axes=[]
    strategies=[]
    for signal in top_signals:
        q=signal.get('audit_quality') or {}
        if not q:
            continue
        logic=signal.get('logic')
        samples=signal.get('symbol_samples')
        for label in reliability_label_from_audit(q, samples):
            labels_by_code.setdefault(label['code'], label)
        role_labels.update(q.get('role_labels') or [])
        if q.get('best_use'): best_uses.append(q.get('best_use'))
        if q.get('fund_usage_hint'): fund_hints.append(q.get('fund_usage_hint'))
        favorable.extend(q.get('favorable_contexts') or [])
        unfavorable.extend(q.get('unfavorable_contexts') or [])
        if q.get('trust_axes'): trust_axes.append(q.get('trust_axes') or {})
        strategies.append({
            'logic': logic,
            'strategy_label': logic_label(logic),
            'labels': reliability_label_from_audit(q, samples),
            'best_use': q.get('best_use'),
            'fund_usage_hint': q.get('fund_usage_hint'),
            'trust_axes': q.get('trust_axes') or {},
            'favorable_contexts': (q.get('favorable_contexts') or [])[:3],
            'unfavorable_contexts': (q.get('unfavorable_contexts') or [])[:3],
        })
    avg_axes={}
    for key in ['return_edge','confidence','tail_safety','regime_fit','execution_reliability','overheat_avoidance','consistency']:
        vals=[float(x.get(key)) for x in trust_axes if x.get(key) is not None]
        if vals:
            avg_axes[key]=round(sum(vals)/len(vals),2)
    ordered=list(labels_by_code.values())
    primary=ordered[0] if ordered else {'code':'no_audit_contract','label':'Audit 계약 없음','kind':'neutral','description':'최신 audit contract를 찾지 못했습니다.'}
    regime=(regime_context or {}).get('regime') or 'unknown'
    return {
        'policy':'audit_labels_context_fit_for_fund_strategy_selection',
        'primary_label': primary,
        'labels': ordered,
        'role_labels': sorted(role_labels),
        'best_uses': list(dict.fromkeys(best_uses)),
        'fund_usage_hints': list(dict.fromkeys(fund_hints)),
        'fund_fit_reason': (list(dict.fromkeys(fund_hints)) or [primary.get('description')])[0],
        'regime_fit': {
            'current_regime': regime,
            'score': avg_axes.get('regime_fit'),
            'favorable_contexts': favorable[:5],
            'unfavorable_contexts': unfavorable[:5],
            'interpretation': 'prefer favorable contexts, downweight unfavorable contexts, collect more samples for thin labels',
        },
        'trust_axes': avg_axes,
        'strategies': strategies[:5],
    }



def audit_quality_score_adjustment(q: dict) -> dict:
    """Translate the auditor's role/trust contract into recommendation scoring.

    The auditor now evaluates strategy quality across trust axes rather than only
    average excess return and win rate. Recommendation ranking should consume the
    same contract so weak-but-current signals surface as research/watch, while
    risk-adjusted candidates can rise without requiring obsolete pass/fail gates.
    """
    if not q:
        return {'adjustment': 0.0, 'penalty': 0.0, 'boost': 0.0, 'reasons': ['missing_audit_contract']}
    axes=q.get('trust_axes') or {}
    role_labels=set(q.get('role_labels') or [])
    best_use=q.get('best_use')
    flags=set(q.get('quality_flags') or [])
    penalty=0.0
    boost=0.0
    reasons=[]

    def axis(name, default=50.0):
        try:
            return float(axes.get(name) if axes.get(name) is not None else default)
        except Exception:
            return default

    for name, low, high, low_penalty, high_boost in [
        ('return_edge', 45, 62, 4.0, 2.5),
        ('confidence', 45, 65, 3.0, 2.0),
        ('tail_safety', 50, 68, 5.0, 2.5),
        ('regime_fit', 45, 65, 3.0, 2.0),
        ('execution_reliability', 45, 65, 3.0, 1.5),
        ('consistency', 45, 62, 3.0, 1.5),
    ]:
        value=axis(name)
        if value < low:
            p=round((low-value)/10*low_penalty, 2)
            penalty += p
            reasons.append(f'{name}_weak')
        elif value >= high:
            b=round((value-high)/10*high_boost, 2)
            boost += min(high_boost, b)
            reasons.append(f'{name}_strong')

    if 'risk_adjusted_candidate' in role_labels:
        boost += 4.0
        reasons.append('risk_adjusted_candidate')
    if 'research_only' in role_labels:
        penalty += 2.0
        reasons.append('research_only')
    if 'weak_excess' in role_labels or 'negative_expected_excess_value' in flags:
        penalty += 3.0
        reasons.append('weak_expected_excess')
    if 'left_tail_risk' in role_labels or 'left_tail_excess_risk' in flags:
        penalty += 4.0
        reasons.append('left_tail_risk')
    try:
        expected_ev = float(q.get('expected_excess_value')) if q.get('expected_excess_value') is not None else None
    except Exception:
        expected_ev = None
    try:
        p25 = float(q.get('p25_excess')) if q.get('p25_excess') is not None else None
    except Exception:
        p25 = None
    try:
        positive_periods = int(q.get('positive_periods') or 0)
        tested_periods = int(q.get('tested_periods') or 0)
    except Exception:
        positive_periods = 0
        tested_periods = 0
    if expected_ev is not None and expected_ev < 0:
        penalty += min(5.0, abs(expected_ev) * 0.7)
        reasons.append('negative_audit_ev')
    if p25 is not None and p25 < -3:
        penalty += min(4.0, abs(p25 + 3) * 0.5)
        reasons.append('audit_left_tail_depth')
    if tested_periods and positive_periods < max(2, tested_periods // 2):
        penalty += 2.0
        reasons.append('audit_period_instability_depth')
    if 'context_sensitive_avoid' in role_labels:
        penalty += 3.0
        reasons.append('context_sensitive_avoid')
    if best_use == 'avoid_or_small_research_weight':
        penalty += 5.0
        reasons.append('avoid_or_small_research_weight')
    elif best_use in ('candidate_generation', 'risk_adjusted_candidate_generation', 'fund_selection_support'):
        boost += 2.0
        reasons.append(str(best_use))
    elif best_use == 'defensive_or_risk_control_sleeve':
        boost += 1.0
        reasons.append('defensive_or_risk_control_sleeve')

    penalty=min(18.0, penalty)
    boost=min(8.0, boost)
    return {'adjustment': round(boost-penalty, 2), 'penalty': round(penalty, 2), 'boost': round(boost, 2), 'reasons': reasons[:8], 'trust_axes': axes, 'role_labels': sorted(role_labels), 'best_use': best_use}


def strategy_success_optimizer_plan() -> dict:
    path = Path('/tmp/strategy_success_optimizer_latest.json')
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding='utf-8')).get('action_plan') or {}
    except Exception:
        return {}

def target_adjustment_acceptance_map() -> dict:
    path = Path('/tmp/recommendation_audit_latest.json')
    if not path.exists():
        return {}
    try:
        summary=(json.loads(path.read_text(encoding='utf-8')).get('summary') or {})
        out={}
        for market, mdata in (summary.get('by_market') or {}).items():
            for logic, ldata in (mdata.get('by_logic') or {}).items():
                tas=ldata.get('target_adjusted_summary') or {}
                if tas:
                    out[(logic, market)] = tas
        return out
    except Exception:
        return {}

def strategy_success_gate(logic: str) -> dict:
    path = Path('/tmp/strategy_success_optimizer_latest.json')
    if not path.exists():
        return {'recommendation_enabled': True, 'trade_eligible_strategy': False, 'tier': 'unknown'}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        return {'recommendation_enabled': True, 'trade_eligible_strategy': False, 'tier': 'unknown'}
    return ((data.get('logic_gates') or {}).get(logic) or {'recommendation_enabled': True, 'trade_eligible_strategy': False, 'tier': 'unknown'})

def symbol_validation_stats(strategy: dict, symbol: str) -> dict:
    logic = strategy.get('logic')
    summary = strategy.get('summary') or {}
    best = {'edge': 0.0, 'samples': 0, 'success_rate_pct': None, 'bucket': 'none', 'source': 'strategy_summary'}
    for bucket in ('strengths', 'weaknesses'):
        for row in summary.get(bucket, []) or []:
            if row.get('symbol') == symbol:
                edge = float(row.get('avg_excess_return_pct') or 0)
                samples = int(row.get('samples') or 0)
                success = float(row.get('success_rate_pct') or 0)
                if bucket == 'weaknesses' and edge > 0:
                    edge = -edge * 0.75
                best = {'edge': edge, 'samples': samples, 'success_rate_pct': success, 'bucket': bucket, 'source': 'strategy_summary'}
                break
    # Current-recommendation validation writes directly to recommendation_validation_results.
    # Use that live DB evidence immediately instead of waiting for the next lifecycle summary
    # refresh; this closes the org-menu loop where sample<10 stayed stale for a full cycle.
    if logic:
        try:
            with sqlite3.connect(get_settings().database_path) as conn:
                conn.row_factory = sqlite3.Row
                row = conn.execute(
                    """
                    SELECT COUNT(*) AS samples,
                           AVG(CASE WHEN result='success' THEN 1.0 ELSE 0.0 END) * 100 AS success_rate_pct,
                           AVG(excess_return_pct) AS avg_excess_return_pct
                    FROM recommendation_validation_results
                    WHERE logic=? AND symbol=? AND action='candidate_buy_zone'
                    """,
                    (logic, symbol),
                ).fetchone()
            live_samples = int(row['samples'] or 0) if row else 0
            if live_samples >= int(best.get('samples') or 0):
                edge = float(row['avg_excess_return_pct'] or 0)
                success = float(row['success_rate_pct'] or 0)
                bucket = 'live_positive' if live_samples >= 3 and edge > 0 else ('live_negative' if live_samples >= 3 and edge < 0 else 'live_thin')
                best = {'edge': edge, 'samples': live_samples, 'success_rate_pct': success, 'bucket': bucket, 'source': 'recommendation_validation_results'}
        except Exception:
            pass
    return best


def confidence_grade(score: float, avg_excess: float, avg_win: float, symbol_samples: int, positive_edges: int, disclosures: dict, financial_quality: dict | None = None) -> dict:
    fq = financial_quality or {}
    if fq.get('warnings') and fq.get('score_adjustment', 0) <= -15:
        return {'level': 'fundamental_risk', 'label': '재무 리스크', 'description': '최근 재무 품질 경고가 커서 보수적 검토 필요'}
    if disclosures.get('high', 0) > 0 or disclosures.get('medium', 0) >= 3:
        return {'level': 'risk_control', 'label': '리스크 제외', 'description': '공시 리스크가 커서 후보에서 제외'}
    if score >= 80 and avg_excess >= 2 and avg_win >= 55:
        return {'level': 'strong', 'label': '검증 강도 높음', 'description': '전략 성과와 현재 신호가 강함'}
    if score >= 65 and avg_excess > 0 and avg_win >= 50 and (symbol_samples >= 8 or positive_edges >= 1):
        return {'level': 'medium', 'label': '검증 강도 중간', 'description': '전략 근거는 있으나 종목별 검증은 더 필요'}
    return {'level': 'weak', 'label': '실험 후보', 'description': '범용 전략 합의 중심이라 종목별 근거는 약함'}



def symbol_return(rows, days: int) -> float | None:
    if len(rows) <= days:
        return None
    now = float(rows[-1]['close'])
    base = float(rows[-days-1]['close'])
    return pct(now, base) if base else None


def build_newbie_reason(symbol: str, action: str, score: float, fund_recommendation_consensus: dict | None, positive_symbol_edges: list[dict], disclosures: dict, upside_1: float | None, downside_stop: float | None, validation_gap_context: dict | None = None) -> dict:
    name=display_name(symbol)
    fund=fund_recommendation_consensus or {}
    gap=validation_gap_context or {}
    buy_funds=int(fund.get('buy_fund_count') or 0)
    weighted_score=round(float(fund.get('weighted_score') or 0),2) if fund else None
    watched = buy_funds > 0 or bool(positive_symbol_edges)
    if buy_funds > 0:
        why=f"상위 paper fund {buy_funds}곳의 매수 기록이 보조 후보 근거로 잡혀 우선 관찰합니다."
    elif positive_symbol_edges:
        why=f"과거 검증에서 이 종목에 양수 edge를 보인 전략이 있어 관심 목록에 둡니다."
    else:
        why="현재 신호는 참고용입니다. 종목 자체 근거가 더 쌓여야 합니다."
    evidence=[]
    if weighted_score is not None:
        evidence.append(f"펀드 합의 점수 {weighted_score}")
    if positive_symbol_edges:
        best_edge=max(positive_symbol_edges, key=lambda x: x.get('symbol_edge_pct',0))
        evidence.append(f"전략/종목 관측치 {len(positive_symbol_edges)}개는 fund/style/context 사후 학습용")
    if upside_1 is not None and downside_stop is not None:
        evidence.append(f"1차 목표 여력 {upside_1}%, 손절 기준 {downside_stop}%")
    if not evidence:
        evidence.append(f"종합 점수 {round(float(score or 0),1)}")
    risks=[]
    if disclosures.get('high') or disclosures.get('medium'):
        risks.append(f"공시 리스크 high {disclosures.get('high',0)}건, medium {disclosures.get('medium',0)}건")
    if gap.get('needs_fixed_d3y_admission') or gap.get('policy') == 'young_d3y_fund_seed_display_only_buy_trade_blocked':
        risks.append('D-3Y 입학 근거가 부족한 펀드 seed라 buy/trade 승인은 차단됩니다')
    if gap.get('is_validation_needed'):
        risks.append('종목별 paper 검증 표본이 더 필요합니다')
    if not risks:
        risks.append('큰 차단 리스크는 제한적이지만 paper-only 기준으로만 봅니다')
    changes=[]
    if gap.get('needs_fixed_d3y_admission'):
        changes.append('해당 fund가 3년 고정 replay 근거를 채우면 판단이 완화될 수 있습니다')
    changes.append('공시 리스크가 커지거나 손절 기준을 이탈하면 관찰/제외로 낮춥니다')
    if action != 'candidate_buy_zone':
        changes.append('종목별 양수 edge와 표본이 늘어나면 다시 추천 강도를 올릴 수 있습니다')
    return {'headline':f"{name}: {'관심 추천 후보' if watched else '관찰 후보'}",'why_watched_or_recommended':why,'key_evidence':evidence[:4],'main_risk':risks[0],'what_would_change_decision':changes[:3],'plain_korean':True,'safety_note':'실거래가 아닌 paper-only 설명이며 D-3Y/admission/trade_eligible gate는 그대로 유지됩니다'}

def build_recommendation_reason(symbol: str, rows, consensus: int, best: dict, avg_active_excess: float, avg_excess_win: float, positive_symbol_edges: list[dict], market20: float | None, disclosures: dict, upside_1: float | None, downside_stop: float | None, fund_recommendation_consensus: dict | None = None, fund_price_adjustment: dict | None = None, fund_price_consensus: dict | None = None) -> str:
    name = display_name(symbol)
    r20 = symbol_return(rows, 20)
    r60 = symbol_return(rows, 60)
    lead = f"{name}{particle(name, '은/는')} "
    parts = []
    if r20 is not None and market20 is not None:
        spread = round(r20 - market20, 2)
        if spread > 5:
            parts.append(f"단기 상승률 자체가 아니라 벤치마크 대비 20일 상대강도(+{spread}%p)를 보조 확인했습니다")
        elif spread < -5:
            parts.append(f"20일 상대강도는 벤치마크보다 {abs(spread)}%p 약해 보수적으로 봅니다")
        else:
            parts.append("20일 흐름은 보조 변수로만 사용하고, 핵심은 고수익 paper fund 합의와 리스크 필터입니다")
    elif r20 is not None:
        parts.append("20일 가격 흐름은 보조 변수로만 사용했습니다")
    if r60 is not None and r60 > 15:
        parts.append(f"60일 추세는 {r60}%로 조건 확인에 보조 반영됐습니다")
    elif r60 is not None and r60 < -10:
        parts.append(f"60일 흐름은 {r60}%로 약해 반등 확인이 필요합니다")

    evidence = []
    if fund_recommendation_consensus:
        buy_funds = int(fund_recommendation_consensus.get('buy_fund_count') or 0)
        weighted_score = round(float(fund_recommendation_consensus.get('weighted_score') or 0), 2)
        evidence.append(f"고수익 paper fund 매수 합의 {buy_funds}표와 가중점수 {weighted_score}")
        if fund_price_adjustment and fund_price_adjustment.get('applied'):
            fp = fund_price_consensus or {}
            evidence.append(f"목표/손절은 fund 보유 가격 합의(target {fp.get('target_median')}, stop {fp.get('stop_median')})를 우선 반영")
        elif fund_price_consensus and fund_price_consensus.get('fund_stop_breached'):
            evidence.append("fund stop 이탈로 가격 합의는 무효화하고 관망 기준으로 표시")
        evidence.append(f"보조 검증 신호 {consensus}개는 후보 검토/리스크 가드레일로만 사용")
    else:
        evidence.append(f"active 전략 {consensus}개가 동시에 후보 구간으로 분류")
        if avg_active_excess is not None:
            evidence.append(f"상위 신호 평균 초과수익 {avg_active_excess}%는 보조 랭킹 근거로만 반영")
    if positive_symbol_edges:
        best_edge = max(positive_symbol_edges, key=lambda x: x.get('symbol_edge_pct', 0))
        evidence.append(f"전략/종목 관측치 {len(positive_symbol_edges)}개는 추천 근거가 아니라 fund/style/context 사후 학습용")
    elif not fund_recommendation_consensus:
        evidence.append("아직 이 종목 고유 edge보다는 범용 active 전략 합의에 가까움")
    else:
        evidence.append("종목 고유 전략 edge는 보조 확인 대상으로만 유지")

    risk = []
    if disclosures.get('high') or disclosures.get('medium'):
        risk.append(f"최근 공시 리스크 H:{disclosures.get('high',0)} M:{disclosures.get('medium',0)}")
    elif disclosures.get('positive'):
        risk.append(f"고위험 공시는 없고 긍정 공시 {disclosures.get('positive',0)}건이 있습니다")
    else:
        risk.append("최근 고위험 공시 부담은 낮습니다")
    if upside_1 is not None and downside_stop is not None:
        reward_risk = abs(upside_1 / downside_stop) if downside_stop else None
        if reward_risk is not None:
            risk.append(f"1차 목표 여력 {upside_1}% / 위험 기준 {downside_stop}%로 보상-위험 비율 약 {round(reward_risk,2)}배")

    return lead + "; ".join(parts[:2]) + ". 핵심 근거: " + ", ".join(evidence) + ". 체크포인트: " + ", ".join(risk) + "."


def explain_decision(action: str, confidence: float, consensus: int, disclosures: dict, financial_quality: dict | None, market20: float | None, total_symbol_samples: int, positive_symbol_edges: list[dict], avg_excess_win: float, upside_1_pct: float | None, downside_stop_pct: float | None) -> dict:
    blockers=[]; cautions=[]; supports=[]
    effective_medium=adjusted_disclosure_medium_count(disclosures)
    fq = financial_quality or {}
    if disclosures.get('high', 0) > 0:
        blockers.append({'code':'disclosure_high','label':'고위험 공시 존재','detail':f"high {disclosures.get('high',0)}건"})
    if effective_medium >= 3:
        blockers.append({'code':'disclosure_medium_cluster','label':'중위험 공시 다수','detail':f"effective medium {effective_medium}건 / raw {disclosures.get('medium',0)}건"})
    elif disclosures.get('medium', 0) >= 3:
        cautions.append({'code':'disclosure_medium_cluster_softened','label':'반복/중립 공시 다수(완화)','detail':f"raw medium {disclosures.get('medium',0)}건 → effective {effective_medium}건"})
    if (fq.get('score_adjustment') or 0) <= -20:
        blockers.append({'code':'financial_hard_risk','label':'재무 품질 강한 경고','detail':', '.join((fq.get('warnings') or [])[:3])})
    if confidence < 60:
        cautions.append({'code':'score_below_buy_gate','label':'매수 후보 점수 미달','detail':f'{confidence} < configured gate'})
    if consensus < 3:
        cautions.append({'code':'low_strategy_consensus','label':'보조 검증 신호 부족','detail':f'보조 신호 {consensus}개'})
    if total_symbol_samples == 0:
        cautions.append({'code':'new_symbol_validation_pending','label':'종목별 검증 대기','detail':'신규/미검증 종목'})
    elif total_symbol_samples < 10:
        cautions.append({'code':'thin_symbol_validation','label':'종목별 검증 제한적','detail':f'{total_symbol_samples}건'})
    # avg_excess_win below target is tracked as aggregate strategy-quality context.
    # Do not repeat it as a per-card caution; it is too common to discriminate candidates.
    if market20 is not None and market20 < -5:
        cautions.append({'code':'market_short_term_weak','label':'벤치마크 단기 약세','detail':f'{market20}%'})
    if upside_1_pct is not None and downside_stop_pct is not None and upside_1_pct < abs(downside_stop_pct):
        cautions.append({'code':'reward_risk_unfavorable','label':'보상/위험 불리','detail':f'목표 {upside_1_pct}%, 위험 {downside_stop_pct}%'})
    if (fq.get('score_adjustment') or 0) <= -15:
        cautions.append({'code':'financial_soft_risk','label':'재무 품질 경고','detail':', '.join((fq.get('warnings') or [])[:3])})
    if confidence >= 60:
        supports.append({'code':'score_pass','label':'점수 기준 통과','detail':str(confidence)})
    if disclosures.get('high',0) == 0 and disclosures.get('medium',0) < 2:
        supports.append({'code':'disclosure_gate_pass','label':'공시 리스크 필터 통과','detail':f"H:{disclosures.get('high',0)} M:{disclosures.get('medium',0)}"})
    if positive_symbol_edges:
        supports.append({'code':'strategy_symbol_observation','label':'전략/종목 관측치 존재','detail':f'{len(positive_symbol_edges)}개 관측치; 추천 승인 근거 아님'})
    if fq.get('supports'):
        supports.append({'code':'financial_support','label':'재무 품질 지원','detail':', '.join(fq.get('supports', [])[:3])})
    if action == 'candidate_buy_zone':
        primary = supports[0]['label'] if supports else '매수 후보 조건 통과'
    elif action == 'avoid':
        primary = blockers[0]['label'] if blockers else (cautions[0]['label'] if cautions else '제외 조건')
    else:
        primary = cautions[0]['label'] if cautions else ('추가 확인 필요' if supports else '관망 유지')
    return {'primary': primary, 'blockers': blockers, 'cautions': cautions, 'supports': supports}


def fmt_pct_value(v, suffix='%'):
    if v is None:
        return '-'
    try:
        return f"{round(float(v),2)}{suffix}"
    except Exception:
        return str(v)


def fmt_price_value(symbol: str, value) -> str:
    if value is None:
        return '-'
    try:
        price = normalize_recommendation_price(symbol, value)
        n = float(price)
        if abs(n - round(n)) < 1e-9:
            return str(int(round(n)))
        return (f"{n:.2f}").rstrip('0').rstrip('.')
    except Exception:
        return str(value)


def normalize_recommendation_price(symbol: str, price):
    if price is None:
        return None
    try:
        return normalize_trade_price(symbol, float(price))
    except Exception:
        return price


def build_entry_plan(symbol: str, close: float, target_1: float, stop_reference: float, technical_context: dict | None, action: str, fund_price_consensus: dict | None = None) -> dict:
    """Suggest a paper-research entry price instead of only upside from current price."""
    tech = technical_context or {}
    fund_price_consensus = fund_price_consensus or {}
    atr_pct = tech.get('atr14_pct')
    try:
        atr_pct = float(atr_pct) if atr_pct is not None else None
    except Exception:
        atr_pct = None
    pullback_pct = 1.2
    reasons = ['현재가 추격 대신 기준 매입가를 별도 제안']
    if atr_pct is not None:
        pullback_pct = max(pullback_pct, min(5.5, atr_pct * 0.65))
        reasons.append(f"ATR {round(atr_pct,2)}% 반영")
    if tech.get('overheated_chase_risk'):
        pullback_pct += 1.8
        reasons.append('단기 과열/추격 리스크 반영')
    if tech.get('atr_bucket') == 'high':
        pullback_pct += 0.8
        reasons.append('고변동성 구간')
    if tech.get('trend_strength') == 'strong' and tech.get('volume_confirmation'):
        pullback_pct -= 0.5
        reasons.append('추세/거래량 확인으로 과도한 대기폭 완화')
    if action != 'candidate_buy_zone':
        pullback_pct += 0.8
        reasons.append('watch/rejected 후보는 더 보수적 기준가 사용')
    pullback_pct = round(max(0.8, min(7.5, pullback_pct)), 2)
    target_buy_price = normalize_recommendation_price(symbol, float(close) * (1 - pullback_pct / 100))
    acceptable_entry_upper_pct = round(max(0.4, pullback_pct * 0.45), 2)
    acceptable_entry_upper = normalize_recommendation_price(symbol, float(close) * (1 - acceptable_entry_upper_pct / 100))
    chase_above_price = normalize_recommendation_price(symbol, float(close) * (1 + max(0.6, (atr_pct or 2.0) * 0.25) / 100))
    fund_entry_anchor = fund_price_consensus.get('entry_anchor_price')
    fund_entry_applied = False
    if fund_entry_anchor and not fund_price_consensus.get('fund_stop_breached'):
        try:
            fund_entry_anchor = float(fund_entry_anchor)
            if fund_entry_anchor > 0:
                target_buy_price = normalize_recommendation_price(symbol, min(fund_entry_anchor, float(close)))
                anchor_gap_pct = pct(fund_entry_anchor, close)
                acceptable_entry_upper = normalize_recommendation_price(symbol, max(float(target_buy_price), min(float(close), fund_entry_anchor * 1.012)))
                acceptable_entry_upper_pct = pct(acceptable_entry_upper, close)
                pullback_pct = round(max(0.0, -float(pct(target_buy_price, close) or 0)), 2)
                chase_above_price = normalize_recommendation_price(symbol, max(float(chase_above_price), fund_entry_anchor * 1.025))
                fund_entry_applied = True
                reasons.insert(0, '고수익 paper fund 실제 매수 합의 가격을 진입 anchor로 사용')
        except Exception:
            fund_entry_anchor = None
    elif fund_price_consensus.get('fund_stop_breached'):
        reasons.insert(0, '고수익 paper fund 손절 기준을 이미 이탈해 해당 fund 가격 anchor는 무효화')
    target_upside_from_entry = pct(target_1, target_buy_price)
    stop_downside_from_entry = pct(stop_reference, target_buy_price)
    reward_risk = None
    if target_upside_from_entry is not None and stop_downside_from_entry is not None and stop_downside_from_entry < 0:
        reward_risk = round(float(target_upside_from_entry) / abs(float(stop_downside_from_entry)), 2)
    if action == 'candidate_buy_zone' and not tech.get('overheated_chase_risk'):
        mode = 'staged_entry_zone'
        label = '분할 관심 매입가'
    elif action == 'candidate_buy_zone':
        mode = 'pullback_required'
        label = '과열 완화 후 관심 매입가'
    else:
        mode = 'watch_entry_only'
        label = '관찰용 목표매입가'
    if fund_entry_applied:
        mode = 'fund_consensus_entry_anchor' if action == 'candidate_buy_zone' else 'fund_consensus_watch_entry_anchor'
        label = 'Fund 합의 기준 매입가'
    return {
        'policy': 'paper_research_target_buy_price_not_order_instruction',
        'mode': mode,
        'label': label,
        'analysis_price': normalize_recommendation_price(symbol, close),
        'target_buy_price': target_buy_price,
        'acceptable_entry_upper': acceptable_entry_upper,
        'chase_above_price': chase_above_price,
        'pullback_from_analysis_price_pct': -pullback_pct,
        'acceptable_entry_pullback_pct': -acceptable_entry_upper_pct,
        'target_1_upside_from_target_buy_pct': target_upside_from_entry,
        'stop_downside_from_target_buy_pct': stop_downside_from_entry,
        'reward_risk_from_target_buy': reward_risk,
        'stop_reference': normalize_recommendation_price(symbol, stop_reference),
        'fund_entry_anchor_price': normalize_recommendation_price(symbol, fund_entry_anchor) if fund_entry_anchor else None,
        'fund_price_consensus_applied': bool(fund_entry_applied),
        'fund_price_consensus': fund_price_consensus if fund_entry_applied else {},
        'reasons': reasons[:6],
        'note': 'paper research 기준가입니다. 실시간 주문/체결 지시가 아니며 다음 완료 일봉에서 재평가합니다.',
    }


def build_recommendation_presentation(symbol: str, action: str, confidence: float, grade: dict, watch_reason: dict, validation_basis: dict, risk_notes: list[str]) -> dict:
    bucket = 'approved' if action == 'candidate_buy_zone' else ('rejected' if action == 'avoid' else 'watch')
    target_count = int(validation_basis.get('target_adjustment_count') or 0)
    target_applied = int(validation_basis.get('target_adjustment_applied_count') or 0)
    target_provisional = int(validation_basis.get('target_adjustment_provisional_count') or 0)
    target_rejected = int(validation_basis.get('target_adjustment_rejected_count') or 0)
    audit_flags = validation_basis.get('audit_quality_flags') or []
    sample_count = int(validation_basis.get('symbol_validation_sample_count') or 0)
    high_conf = int(validation_basis.get('high_confidence_historical_strategy_count') or 0)
    trade_strats = int(validation_basis.get('trade_eligible_strategy_count') or 0)
    avg_excess = validation_basis.get('avg_active_excess_return_pct')
    excess_win = validation_basis.get('avg_excess_win_rate_pct')
    decision_label = '매수 후보' if bucket == 'approved' else ('제외/보류' if bucket == 'rejected' else '관찰')
    status_line = f"{decision_label} · 점수 {round(float(confidence or 0),1)} · {(grade or {}).get('label') or (grade or {}).get('grade') or '검증 대기'}"
    blockers=[]
    if trade_strats == 0:
        blockers.append('실거래 가능 전략 0개')
    if high_conf == 0:
        blockers.append('고신뢰 과거검증 전략 없음')
    if validation_basis.get('audit_hard_downgrade'):
        blockers.append('audit hard downgrade')
    if validation_basis.get('thin_no_edge_gate'):
        blockers.append('종목별 edge 표본 부족')
    if target_count and not target_applied:
        blockers.append(f"목표가 보정 미채택 {target_rejected}건" + (f"/표본대기 {target_provisional}건" if target_provisional else ''))
    positives=[]
    if avg_excess is not None:
        positives.append(f"시장 대비 전략 성과 {fmt_pct_value(avg_excess)}")
    if audit_flags:
        positives.append('전략 라벨: ' + ', '.join(audit_flag_label(x) for x in audit_flags[:2]))
    if validation_basis.get('preferred_historical_edge_count'):
        positives.append(f"선호 시장/전략 edge {validation_basis.get('preferred_historical_edge_count')}개")
    if validation_basis.get('financial_supports'):
        positives.append('재무: ' + ', '.join((validation_basis.get('financial_supports') or [])[:2]))
    fund_consensus = validation_basis.get('fund_consensus') or {}
    fund_votes = int(fund_consensus.get('votes') or fund_consensus.get('vote_count') or 0)
    fund_score = fund_consensus.get('weighted_score')
    fund_boost = validation_basis.get('fund_consensus_score_boost') or 0
    if fund_votes:
        positives.append(f"Fund 지지 {fund_votes}표 · 가중점수 {fmt_pct_value(fund_score, '')} · 보조점수 +{fmt_pct_value(fund_boost, '')}")
    supply_explanation=validation_basis.get('supply_close_explanation') if validation_basis.get('supply_close_context') else None
    supply_adj = validation_basis.get('supply_close_score_adjustment_pct') or 0
    investor_adj = validation_basis.get('investor_flow_seed_adjustment_pct') or 0
    if supply_explanation:
        positives.append(supply_explanation + (f" · 수급/거래주체 보조점수 +{fmt_pct_value(supply_adj, '')}" if supply_adj else ''))
    if investor_adj:
        inv = (validation_basis.get('investor_flow_seed_context') or {}).get('investors') or []
        positives.append(f"거래주체 seed 보조지지 {', '.join(inv) if inv else '감지'} · +{fmt_pct_value(investor_adj, '')}")
    checks=[]
    if sample_count == 0:
        checks.append('종목별 조건 라벨 보강 필요')
    if audit_flags:
        checks.append('Audit flags: ' + ', '.join(audit_flags[:4]))
    checks.extend([x.replace('관망 이유: ','') for x in (risk_notes or [])[:3]])
    if validation_basis.get('investor_flow_status') == 'not_available_in_local_db':
        checks.append('거래주체 데이터 미연동: 외국인/기관/개인 순매수는 아직 실제 근거로 쓰지 않음')
    entry_plan = validation_basis.get('entry_plan') or {}
    if entry_plan:
        positives.append(f"목표매입가 {fmt_price_value(symbol, entry_plan.get('target_buy_price'))} · 허용상단 {fmt_price_value(symbol, entry_plan.get('acceptable_entry_upper'))} · 추격금지 {fmt_price_value(symbol, entry_plan.get('chase_above_price'))} 초과")
        if entry_plan.get('mode') != 'staged_entry_zone':
            checks.append((entry_plan.get('label') or '목표매입가') + ': 현재가 추격보다 pullback 확인 우선')
    target_summary = None
    if target_count:
        target_summary = {
            'proposed': target_count,
            'applied': target_applied,
            'provisional': target_provisional,
            'rejected': target_rejected,
            'plain': f"목표가 보정 제안 {target_count}건 중 적용 {target_applied}건, 표본대기 {target_provisional}건, 거절 {target_rejected}건",
        }
    return {
        'status_line': status_line,
        'decision_label': decision_label,
        'primary_blockers': blockers[:5],
        'positive_factors': positives[:5],
        'next_checks': checks[:6],
        'target_adjustment_summary': target_summary,
        'audit_summary': {
            'min_quality_score': validation_basis.get('audit_quality_min_score'),
            'flags': audit_flags[:8],
            'penalty_total': validation_basis.get('audit_quality_penalty_total'),
        },
    }


def build_human_decision_summary(symbol: str, action: str, confidence: float, grade: dict, watch_reason: dict, validation_basis: dict, risk_notes: list[str], investment_committee: dict | None = None) -> dict:
    name = display_name(symbol)
    syn = ((investment_committee or {}).get('synthesis') or {})
    decision = syn.get('decision')
    cautions = watch_reason.get('cautions') or []
    supports = watch_reason.get('supports') or []
    blockers = watch_reason.get('blockers') or []
    samples = validation_basis.get('symbol_validation_sample_count') or 0
    excess = validation_basis.get('avg_active_excess_return_pct')
    win = validation_basis.get('avg_excess_win_rate_pct')
    r20 = validation_basis.get('symbol_20d_return_pct')
    m20 = validation_basis.get('benchmark_20d_return_pct')
    r60 = validation_basis.get('symbol_60d_return_pct')
    pos_edges = validation_basis.get('positive_symbol_edge_count') or 0
    fin = validation_basis.get('financial_supports') or []
    tech = validation_basis.get('technical_risk_context') or {}
    supply_text = validation_basis.get('supply_close_explanation') if validation_basis.get('supply_close_context') else None
    if action == 'candidate_buy_zone' and decision != 'reject':
        headline = "근거 확인 후 paper 추적 후보"
        next_action = "목표가, 손절 기준, 검증 강도를 확인하세요."
    elif action == 'avoid' or blockers or decision == 'reject':
        headline = "아직 매수 후보로 보기엔 근거 부족"
        next_action = "리스크 해소 또는 검증 표본 보강 후 다시 확인하세요."
    else:
        headline = "관찰 유지, 추가 검증 대기"
        next_action = "가격 갱신과 추가 검증 후 우선순위를 다시 확인하세요."

    why = []
    # Prefer symbol-specific evidence over generic score/strategy boilerplate.
    if r20 is not None and m20 is not None:
        spread = round(float(r20) - float(m20), 2)
        if spread >= 5:
            why.append(f"20일 상대강도가 벤치마크보다 +{spread}%p 강합니다")
        elif spread <= -5:
            why.append(f"20일 상대강도는 벤치마크보다 {abs(spread)}%p 약합니다")
        else:
            why.append(f"20일 흐름은 벤치마크와 비슷합니다({r20}% vs {m20}%)")
    elif r20 is not None:
        why.append(f"20일 가격 흐름은 {r20}%입니다")
    if r60 is not None and abs(float(r60)) >= 8:
        why.append(f"60일 추세는 {r60}%입니다")
    if fin:
        why.append("재무 확인: " + ", ".join(fin[:2]))
    if supply_text:
        why.append(supply_text.rstrip('.'))
    if pos_edges:
        why.append(f"이 종목에서 양수 edge가 확인된 전략이 {pos_edges}개 있습니다")
    elif samples == 0:
        why.append("단, 종목별 과거 edge는 아직 확인되지 않았습니다")
    if tech:
        tech_bits=[]
        if tech.get('trend_strength') == 'strong': tech_bits.append('추세 강함')
        if tech.get('volume_confirmation'): tech_bits.append('거래량 확인')
        if tech.get('atr_bucket') == 'high': tech_bits.append('변동성 높아 소액 관찰')
        if tech_bits: why.append('기술 컨텍스트: ' + ', '.join(tech_bits[:3]))
    # Score-pass is a threshold explanation, not a standalone recommendation reason.
    non_score_supports=[x for x in supports if x.get('code') != 'score_pass']
    if not why and non_score_supports:
        why.append(f"보조 근거: {non_score_supports[0]['label']}")
    if excess is not None and len(why) < 3:
        why.append(f"전략 묶음 평균 초과수익 {excess}%는 보조 랭킹 근거로만 반영됩니다")
    if validation_basis.get('audit_quality_flags') and len(why) < 4:
        why.append('전략 신뢰 라벨: ' + ', '.join(audit_flag_label(x) for x in (validation_basis.get('audit_quality_flags') or [])[:2]))

    main_risk = None
    if blockers:
        main_risk = blockers[0]['label']
    elif cautions:
        main_risk = cautions[0]['label']
    elif risk_notes:
        main_risk = risk_notes[0].replace('관망 이유: ', '')
    else:
        main_risk = "뚜렷한 차단 사유는 제한적이지만, paper research 후보로만 봐야 합니다."

    committee_text = ""
    if syn.get('summary'):
        if decision == 'committee_support':
            committee_text = "위원회는 이 후보를 지지했습니다."
        elif decision == 'watch':
            committee_text = "위원회는 추가 확인이 필요하다고 봤습니다."
        elif decision == 'reject':
            committee_text = "위원회는 아직 지지하지 않았습니다."

    score_gate_text = '점수는 60 이상이면 후보권, 65 이상이면 기본 매수 후보권으로 봅니다.'
    grade_desc = (grade or {}).get('description') or '검증 강도는 추가 확인이 필요합니다.'
    confidence_text = f"{score_gate_text} 현재 점수 {confidence}: {grade_desc}"
    return {
        'headline': headline,
        'why_now': '. '.join(why[:5]) + ('.' if why else ''),
        'main_risk': main_risk,
        'committee_view': committee_text,
        'suggested_action': next_action,
        'confidence_explanation': confidence_text,
    }




def latest_market_context() -> dict:
    path = Path('/tmp/market_context_latest.json')
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        return {}

def latest_supply_close_context() -> dict:
    path = Path('/tmp/supply_close_strength_scout_latest.json')
    if not path.exists(): return {}
    try: data=json.loads(path.read_text(encoding='utf-8'))
    except Exception: return {}
    by={}
    for row in data.get('items') or []:
        sym=str(row.get('symbol') or '').upper().strip()
        if sym: by[sym]=row
    return {'run_at':data.get('run_at'),'summary':data.get('summary') or {},'by_symbol':by,'warnings':data.get('warnings') or []}

def supply_close_context_for_symbol(symbol: str, context: dict | None = None) -> dict:
    ctx=context or latest_supply_close_context()
    row=(ctx.get('by_symbol') or {}).get(str(symbol).upper()) or {}
    if not row: return {}
    f=row.get('features') or {}
    return {'symbol':row.get('symbol'),'bucket':row.get('bucket'),'score':row.get('score'),'latest_date':row.get('latest_date'),'reasons':row.get('reasons') or [],'cautions':row.get('cautions') or [],'volume_vs_20d':f.get('volume_vs_20d'),'volume_vs_60d':f.get('volume_vs_60d'),'close_position_in_day_range':f.get('close_position_in_day_range'),'body_pct':f.get('body_pct'),'return_20d_pct':f.get('return_20d_pct'),'investor_flow_status':row.get('investor_flow_status'),'policy':row.get('policy') or 'paper_research_watch_boost_only','explanation_policy':'price_volume_close_strength_proxy_slightly_upweighted_validation_gated_yet'}

def supply_close_score_adjustment(ctx: dict) -> dict:
    """Small paper-research score overlay from price/volume/close-strength proxy."""
    if not ctx:
        return {'adjustment': 0.0, 'tier': 'not_available', 'reason': 'investor_flow_data_not_ingested'}
    bucket=str(ctx.get('bucket') or '').lower()
    raw_score=float(ctx.get('score') or 0)
    cautions=ctx.get('cautions') or []
    adj=0.0; tier='proxy_watch'
    if bucket == 'strong': adj += 4.8; tier='proxy_strong'
    elif bucket == 'watch': adj += 2.4
    elif raw_score >= 70: adj += 3.6; tier='proxy_strong'
    elif raw_score >= 55: adj += 1.8
    for key, hi, lo, hi_adj, lo_adj in [('volume_vs_20d',1.8,0.8,1.0,-0.8), ('close_position_in_day_range',0.75,0.45,1.0,-1.0)]:
        try:
            v=ctx.get(key)
            if v is not None and float(v) >= hi: adj += hi_adj
            elif v is not None and float(v) < lo: adj += lo_adj
        except Exception: pass
    try:
        if ctx.get('body_pct') is not None and float(ctx.get('body_pct')) >= 45: adj += 0.5
    except Exception: pass
    if cautions: adj -= min(2.0, 0.8 * len(cautions))
    adj=max(-2.0, min(6.0, adj))
    return {'adjustment': round(adj,2), 'tier': tier, 'reason': 'price_volume_close_strength_proxy_slightly_upweighted_validation_gated', 'raw_score': raw_score, 'bucket': bucket or None, 'caution_count': len(cautions)}


def supply_close_plain_text(ctx: dict) -> str:
    if not ctx:
        return '거래주체 DB seed가 없으면 가격·거래량·종가 위치 proxy만 보조근거로 사용합니다.'
    bits=[]
    if ctx.get('volume_vs_20d') is not None: bits.append(f"20일 평균 대비 거래량 {ctx.get('volume_vs_20d')}x")
    if ctx.get('volume_vs_60d') is not None: bits.append(f"60일 평균 대비 {ctx.get('volume_vs_60d')}x")
    if ctx.get('close_position_in_day_range') is not None: bits.append(f"일중 range 내 종가 위치 {ctx.get('close_position_in_day_range')}")
    if ctx.get('body_pct') is not None: bits.append(f"몸통 {ctx.get('body_pct')}%")
    reason=', '.join(bits[:4]) if bits else ', '.join((ctx.get('reasons') or [])[:3])
    caveat='외국인/기관 seed는 DB에 저장된 provisional evidence이며, 정식 순매수 시계열 검증 전까지는 수급 proxy와 함께 약한 보조근거로만 씁니다.'
    if ctx.get('cautions'): caveat += ' 주의: ' + ', '.join((ctx.get('cautions') or [])[:2])
    return f"수급/종가강도: {reason}. {caveat}"


def investor_flow_plain_text(ctx: dict) -> str:
    if not ctx:
        return '거래주체 seed 없음 - 가격/거래량/종가 위치 proxy만 보조근거로 사용'
    status=ctx.get('coverage_status')
    if status == 'us_market_not_applicable':
        return '거래주체 seed 미적용: 한국 외국인/기관 seed 전용 데이터라 US 종목에는 적용하지 않음'
    if status == 'kosdaq_seed_ingestion_gap':
        return '거래주체 seed 공백: 현재 KOSDAQ 외국인/기관 seed 수집 공백으로 가격/거래량 proxy만 사용'
    if status == 'not_in_current_investor_flow_seed':
        return '거래주체 seed 밖: 현재 외국인/기관 상위 seed에는 없어서 가격/거래량 proxy만 사용'
    investors=', '.join(ctx.get('investors') or []) or '감지'
    rank=ctx.get('best_rank')
    date=ctx.get('latest_date') or str(ctx.get('captured_at') or '')[:10]
    if ctx.get('db_linked'):
        return f"거래주체 DB seed 연동: {investors} 관심/순매수 상위 감지" + (f" - best rank {rank}" if rank else '') + (f" - {date}" if date else '') + ' - 정식 순매수 시계열 검증 전까지 약한 보조근거'
    return f"거래주체 seed: {investors} 감지" + (f" - best rank {rank}" if rank else '') + ' - DB 미저장 seed 보조근거'

def latest_mover_context() -> dict:
    out={'seed_by_symbol':{},'shock_by_symbol':{}}
    for path,key in (('/tmp/market_mover_seed_latest.json','seed_by_symbol'),('/tmp/market_shock_mover_scout_latest.json','shock_by_symbol')):
        p=Path(path)
        if not p.exists():
            continue
        try:
            data=json.loads(p.read_text(encoding='utf-8'))
        except Exception:
            continue
        rows=[]
        if key == 'seed_by_symbol':
            rows=data.get('top_stock_items') or data.get('items') or []
        else:
            rows=(data.get('top_surges') or []) + (data.get('top_crashes') or [])
        for row in rows:
            sym=str(row.get('symbol') or '').upper().strip()
            if sym:
                out[key][sym]=row
    return out

def mover_context_for_symbol(symbol: str, context: dict | None = None) -> dict:
    ctx=context or latest_mover_context()
    seed=(ctx.get('seed_by_symbol') or {}).get(symbol) or {}
    shock=(ctx.get('shock_by_symbol') or {}).get(symbol) or {}
    if not seed and not shock:
        return {}
    ch=shock.get('return_1d_pct', seed.get('change_pct'))
    try: signed_ch=float(ch or 0)
    except Exception: signed_ch=0.0
    abs_ch=abs(signed_ch)
    timing=shock.get('data_timing') or seed.get('data_timing') or 'provisional_intraday_seed'
    is_provisional='provisional' in str(timing) or 'intraday' in str(timing)
    adjustment=0.0
    if signed_ch > 0:
        if abs_ch >= 20: adjustment=3.0
        elif abs_ch >= 10: adjustment=2.0
        elif abs_ch >= 5: adjustment=1.0
        if is_provisional:
            adjustment=min(adjustment,2.0)
    else:
        if abs_ch >= 20: adjustment=-12.0
        elif abs_ch >= 15: adjustment=-9.0
        elif abs_ch >= 10: adjustment=-6.0
        elif abs_ch >= 5: adjustment=-3.0
    crash_quarantine=bool(signed_ch <= -15.0)
    return {'symbol':symbol,'name':seed.get('name') or shock.get('name'),'source':seed.get('source') or shock.get('source'),'direction':seed.get('direction') or ('gainer' if signed_ch>0 else 'loser'),'change_pct':ch,'shock_score':shock.get('shock_score'),'data_timing':timing,'provisional':is_provisional,'recommendation_link_policy':'directional_score_adjustment_and_crash_quarantine','context_score_boost':adjustment,'directional_score_adjustment':adjustment,'crash_quarantine':crash_quarantine,'main_surface_eligible':not crash_quarantine}


def falling_knife_guard(rows, mover_context: dict | None = None) -> dict:
    """Quarantine confirmed or intraday crash continuation from the main surface."""
    latest_return=None
    if len(rows) >= 2:
        try:
            prev=float(rows[-2]['close'])
            latest_return=round((float(rows[-1]['close']) / prev - 1) * 100, 2) if prev else None
        except Exception:
            latest_return=None
    try:
        mover_return=float((mover_context or {}).get('change_pct'))
    except (TypeError, ValueError):
        mover_return=None
    observed=[x for x in (latest_return, mover_return) if x is not None]
    worst_return=min(observed) if observed else None
    reasons=[]
    if latest_return is not None and latest_return <= -15:
        reasons.append('confirmed_daily_drop_15_plus')
    if mover_return is not None and mover_return <= -15:
        reasons.append('intraday_drop_15_plus')
    if latest_return is not None and latest_return <= -10 and mover_return is not None and mover_return <= -10:
        reasons.append('multi_session_or_intraday_crash_continuation')
    quarantine=bool(reasons)
    adjustment=0.0
    if worst_return is not None:
        if worst_return <= -20: adjustment=-12.0
        elif worst_return <= -15: adjustment=-9.0
        elif worst_return <= -10: adjustment=-6.0
        elif worst_return <= -5: adjustment=-3.0
    return {
        'active': bool(worst_return is not None and worst_return <= -10),
        'quarantine': quarantine,
        'main_surface_eligible': not quarantine,
        'latest_completed_daily_return_pct': latest_return,
        'mover_return_pct': mover_return,
        'worst_observed_return_pct': worst_return,
        'directional_score_adjustment': adjustment,
        'cooldown_sessions': 2 if quarantine else 0,
        'reasons': reasons,
        'policy': 'daily_minus_15_or_crash_continuation_research_watch_only',
    }

def mover_seed_symbols(limit:int=120) -> list[str]:
    ctx=latest_mover_context()
    rows=list((ctx.get('seed_by_symbol') or {}).values())
    rows=[r for r in rows if r.get('probable_stock') is not False]
    rows=sorted(rows,key=lambda r: abs(float(r.get('change_pct') or 0)), reverse=True)
    return [str(r.get('symbol')).upper() for r in rows if r.get('symbol')][:limit]

def latest_investor_flow_seed_context() -> dict:
    path=Path('/tmp/investor_flow_seed_latest.json')
    if not path.exists(): return {}
    try: data=json.loads(path.read_text(encoding='utf-8'))
    except Exception: return {}
    by={}
    for row in data.get('top_symbols') or []:
        sym=str(row.get('symbol') or '').upper().strip()
        if sym: by[sym]=row
    return {'run_at': data.get('run_at'), 'summary': data.get('summary') or {}, 'by_symbol': by, 'warnings': data.get('warnings') or [], 'contract': data.get('contract') or {}}

def investor_flow_seed_context_for_symbol(symbol: str, context: dict | None = None, conn=None) -> dict:
    sym=str(symbol).upper().strip()
    market=market_of(sym)
    db_rows=[]
    if conn is not None:
        try:
            db_rows=latest_investor_flow_for_symbol(sym, conn=conn, lookback_days=5)
        except Exception:
            db_rows=[]
    if db_rows:
        investors=[]; sources=[]; best_rank=None; latest_date=None; captured_at=None
        for r in db_rows:
            inv=r['investor_type']
            if inv not in investors: investors.append(inv)
            rank=r['rank']
            if rank is not None and (best_rank is None or rank < best_rank): best_rank=rank
            if latest_date is None or r['date'] > latest_date: latest_date=r['date']
            if captured_at is None or r['captured_at'] > captured_at: captured_at=r['captured_at']
            sources.append({'investor':inv,'rank':rank,'raw_numeric_values':[], 'raw_text':r['raw_text'], 'source':r['source'], 'date':r['date'], 'authority':r['authority']})
        return {'symbol':sym,'market':'KR','investors':investors,'best_rank':best_rank,'sources':sources,'captured_at':captured_at,'latest_date':latest_date,'authority':'db_persisted_provisional_seed','db_linked':True,'data_quality':'provisional_delayed_scraped'}
    ctx=context or latest_investor_flow_seed_context()
    row=(ctx.get('by_symbol') or {}).get(sym) or {}
    if row:
        row=dict(row); row.setdefault('db_linked', False)
        return row
    if market == 'US':
        return {'symbol': sym, 'market': market, 'investors': [], 'coverage_status': 'us_market_not_applicable', 'authority': 'kr_investor_flow_seed_only'}
    if sym.endswith('.KQ'):
        return {'symbol': sym, 'market': market, 'investors': [], 'coverage_status': 'kosdaq_seed_ingestion_gap', 'authority': 'paper_monitoring_seed_only'}
    return {'symbol': sym, 'market': market, 'investors': [], 'coverage_status': 'not_in_current_investor_flow_seed', 'authority': 'paper_monitoring_seed_only'}

def investor_flow_weight_multiplier() -> dict:
    try:
        packet=json.loads(Path('/tmp/supply_weight_evaluator_latest.json').read_text(encoding='utf-8'))
    except Exception:
        return {'multiplier': 1.0, 'source': 'default_no_supply_weight_evaluator'}
    group=((packet.get('summary') or {}).get('investor_flow_seed') or {}).get('with_investor_flow_seed') or {}
    gate=group.get('gate') or {}
    try:
        multiplier=float(gate.get('suggested_multiplier') or 1.0)
    except Exception:
        multiplier=1.0
    # Keep this bounded: investor-flow is still provisional scraped evidence.
    multiplier=max(0.75, min(1.10, multiplier))
    return {
        'multiplier': multiplier,
        'decision': gate.get('decision'),
        'reason': gate.get('reason'),
        'complete_count': group.get('complete_count'),
        'avg_excess_return_pct': group.get('avg_excess_return_pct'),
        'hit_rate_pct': group.get('hit_rate_pct'),
        'source': 'supply_weight_evaluator_latest',
    }

def investor_flow_score_adjustment(ctx: dict) -> dict:
    # Provisional/delayed Naver top-list flow: small monitoring boost only.
    if not ctx:
        return {'adjustment': 0.0, 'tier': 'not_available', 'reason': 'not_in_investor_flow_seed'}
    investors=ctx.get('investors') or []
    if not investors:
        return {'adjustment': 0.0, 'tier': 'not_available', 'reason': ctx.get('coverage_status') or 'not_in_investor_flow_seed'}
    try: rank=float(ctx.get('best_rank') or 99)
    except Exception: rank=99
    adj=0.4
    if 'foreign' in investors: adj += 0.35
    if 'institution' in investors: adj += 0.45
    if rank <= 3: adj += 0.35
    elif rank <= 5: adj += 0.2
    weight=investor_flow_weight_multiplier()
    raw_adj=max(0.0, min(1.4, adj))
    adj=max(0.0, min(1.4, raw_adj * float(weight.get('multiplier') or 1.0)))
    return {'adjustment': round(adj,2), 'raw_adjustment': round(raw_adj,2), 'tier': 'investor_flow_seed_proxy', 'reason': 'naver_foreign_institution_seed_slight_monitoring_boost_validation_gated_outcome_weighted', 'investors': investors, 'best_rank': ctx.get('best_rank'), 'outcome_weight': weight}

def investor_flow_seed_symbols(limit:int=120) -> list[str]:
    ctx=latest_investor_flow_seed_context()
    rows=list((ctx.get('by_symbol') or {}).values())
    return [str(r.get('symbol')).upper() for r in rows if r.get('symbol')][:limit]

def market_context_for_symbol(symbol: str, context: dict) -> dict:
    summary = context.get('summary') or {}
    impact_map = context.get('impact_map') or {}
    market = market_of(symbol)
    matches=[]
    for theme,row in ((impact_map.get(market) or {}).items()):
        symbols = row.get('affected_symbols') if market == 'KR' else row.get('source_symbols')
        if symbol in (symbols or []):
            matches.append({
                'theme': theme,
                'label': row.get('label') or theme,
                'impact_score': row.get('impact_score') or summary.get('cross_market_impact_score'),
                'source_tags': row.get('source_tags') or [],
                'expected_impact': row.get('expected_impact'),
                'gap_chase_risk': row.get('gap_chase_risk') or summary.get('gap_chase_risk'),
                'risk_note': row.get('risk_note'),
                'summary': row.get('summary'),
            })
    fx = summary.get('fx_context') or {}
    if market == 'KR' and fx.get('available'):
        fx_score = float(fx.get('impact_score') or 50)
        matches.append({
            'theme': 'usdkrw',
            'label': 'USD/KRW 환율 컨텍스트',
            'impact_score': fx_score,
            'source_tags': fx.get('tags') or [],
            'expected_impact': fx.get('kr_equity_impact'),
            'gap_chase_risk': summary.get('gap_chase_risk'),
            'risk_note': fx.get('risk_note'),
            'summary': f"USD/KRW {fx.get('usdkrw')} · 1D {fx.get('return_1d_pct')}% · 5D {fx.get('return_5d_pct')}%",
            'fx_context': fx,
        })
    if not matches:
        return {}
    best=dict(max(matches,key=lambda x: float(x.get('impact_score') or 0)))
    boost=0.0
    if best.get('theme') == 'usdkrw':
        boost = 1.0 if float(best.get('impact_score') or 0) >= 70 else (-1.0 if float(best.get('impact_score') or 0) <= 35 else 0.0)
    if best.get('expected_impact') == 'positive' and float(best.get('impact_score') or 0) >= 62:
        boost = 4.0 if float(best.get('impact_score') or 0) >= 75 else 2.0
    if best.get('gap_chase_risk') == 'high_chase_risk':
        boost = min(boost, 2.0)
    best['matches']=[dict(x) for x in matches]
    best['context_score_boost']=boost
    return best


def next_trade_issue_context_for_symbol(symbol: str) -> dict:
    path = Path('/tmp/next_trade_issue_context_latest.json')
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        return {}
    row = (data.get('by_symbol') or {}).get(symbol.upper())
    if not isinstance(row, dict):
        return {}
    adjustment = float(row.get('context_score_adjustment') or 0)
    # This is a pre-trade context nudge, not trade authority.
    adjustment = max(-8.0, min(3.0, adjustment))
    out = dict(row)
    out['context_score_boost'] = adjustment
    out['authority'] = data.get('authority')
    return out

def latest_audit_quality_by_logic() -> dict:
    data = latest_artifact('recommendation_audit_latest') or read_json('/tmp/recommendation_audit_latest.json')
    summary=data.get('summary') or {}
    by_logic=summary.get('by_logic') or {}
    improvement_plan=summary.get('strategy_trust_improvement_plan') or summary.get('audit_score_improvement_plan') or {}
    out={}
    for logic, row in by_logic.items():
        gate = audit_buy_zone_authority_gate(row)
        authority_profile=row.get('audit_authority_context_profile') or {}
        out[logic]={'verdict':row.get('verdict'),'quality_score':row.get('quality_score'),'quality_grade':row.get('quality_grade'),'quality_flags':row.get('quality_flags') or [],'wilson_low':row.get('success_rate_wilson_low_pct'),'p10_excess':row.get('p10_excess_return_pct'),'p25_excess':row.get('p25_excess_return_pct'),'expected_excess_value':row.get('expected_excess_value_pct'),'positive_periods':row.get('positive_periods'),'tested_periods':row.get('tested_periods'),'recent_delta':row.get('recent_vs_long_term_excess_delta_pct'),'conditional_context_profile':row.get('conditional_context_profile') or {},'audit_authority_context_profile':authority_profile,'authorized_audit_contexts':(authority_profile.get('authorized_contexts') or [])[:5],'blocked_audit_contexts':(authority_profile.get('blocked_contexts') or [])[:5],'strategy_role_profile':row.get('strategy_role_profile') or {},'role_labels':((row.get('strategy_role_profile') or {}).get('role_labels') or []),'best_use':((row.get('strategy_role_profile') or {}).get('best_use')),'trust_axes':((row.get('strategy_role_profile') or {}).get('trust_axes') or {}),'fund_usage_hint':((row.get('strategy_role_profile') or {}).get('fund_usage_hint')),'favorable_contexts':((row.get('conditional_context_profile') or {}).get('favorable_contexts') or [])[:5],'unfavorable_contexts':((row.get('conditional_context_profile') or {}).get('unfavorable_contexts') or [])[:5],'strategy_trust_improvement_plan':improvement_plan,'buy_zone_authority':gate.get('buy_zone_authority'),'buy_zone_authority_blockers':gate.get('blockers'),'buy_zone_authority_policy':gate.get('policy')}
    return out


def audit_buy_zone_authority_gate(row: dict) -> dict:
    """Convert audit improvement proposals into explicit buy-zone authority.

    Weak audit evidence may still be useful for research/watch candidates, but
    negative EV, left-tail, or unstable-period evidence cannot grant buy-zone
    authority until a repaired context/exit policy earns positive evidence.
    """
    flags = set(row.get('quality_flags') or [])
    blockers = []
    ev = row.get('expected_excess_value_pct')
    p10 = row.get('p10_excess_return_pct')
    p25 = row.get('p25_excess_return_pct')
    positive_periods = int(row.get('positive_periods') or 0)
    tested_periods = int(row.get('tested_periods') or 0)
    required_positive_periods = max(2, tested_periods // 2) if tested_periods else 0
    if 'negative_expected_excess_value' in flags or (ev is not None and float(ev) <= 0):
        blockers.append('negative_expected_excess_value')
    if 'left_tail_excess_risk' in flags and ((p25 is not None and float(p25) < -3) or (p10 is not None and float(p10) <= -8)):
        blockers.append('left_tail_excess_risk')
    if 'period_instability' in flags and tested_periods and positive_periods < required_positive_periods:
        blockers.append('period_instability')
    if 'no_positive_average_excess' in flags:
        blockers.append('no_positive_average_excess')
    authority_profile = row.get('audit_authority_context_profile') or {}
    if not authority_profile.get('authorized_context_count'):
        blockers.append('no_authorized_audit_context')
    return {
        'buy_zone_authority': not blockers,
        'blockers': sorted(set(blockers)),
        'policy': 'audit_positive_ev_tail_period_and_context_authority_required_for_buy_zone_authority',
        'required_positive_periods': required_positive_periods,
    }






def latest_kr_audit_repair_context() -> dict:
    data = latest_artifact('kr_recommendation_audit_repair_latest') or read_json('/tmp/kr_recommendation_audit_repair_latest.json')
    weak_pairs = set()
    weak_symbols = set()
    weak_contexts = []
    weak_context_keys = set()
    promising_pairs = set()
    actions = data.get('proposed_actions') or [] if isinstance(data, dict) else []
    for action in actions:
        name = action.get('action')
        for cohort in action.get('cohorts') or []:
            key = str(cohort.get('key') or '')
            if not key:
                continue
            if name in ('quarantine_logic_symbol_pairs', 'weak_symbol_quarantine_review'):
                if '|' in key:
                    weak_pairs.add(key.upper())
                    sym = key.split('|', 1)[1].upper().strip()
                    if sym:
                        weak_symbols.add(sym)
                else:
                    weak_symbols.add(key.upper())
            elif name == 'quarantine_or_route_weak_logic_context_pairs':
                weak_contexts.append({'key': key, 'avg_excess_return_pct': cohort.get('avg_excess_return_pct'), 'samples': cohort.get('samples')})
                weak_context_keys.add(key.upper())
            elif name == 'prioritize_validation_for_promising_weak_sample_cohorts' and '|' in key:
                promising_pairs.add(key.upper())
    return {
        'run_at': data.get('run_at') if isinstance(data, dict) else None,
        'weak_logic_symbol_pairs': sorted(weak_pairs),
        'weak_symbols': sorted(weak_symbols),
        'weak_contexts': weak_contexts[:8],
        'weak_context_keys': sorted(weak_context_keys),
        'promising_logic_symbol_pairs': sorted(promising_pairs),
        'policy': 'kr_audit_repair_quarantine_blocks_buy_zone_and_routes_validation_only',
    }


def kr_audit_logic_context_key(logic: str, reasons: list | None) -> str:
    cleaned = []
    for reason in (reasons or [])[:2]:
        normalized = re.sub(r'[-+]?\d+(?:\.\d+)?%?', '#', str(reason).split(' / ')[0])
        cleaned.append(normalized[:80])
    return f"{logic} :: {'; '.join(cleaned)}" if cleaned else str(logic)

def latest_short_horizon_profile() -> dict:
    path = Path('/tmp/short_horizon_profit_profile_latest.json')
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        return {}
    by_logic = data.get('by_logic') or {}
    out={str(k): v for k, v in by_logic.items()}
    out['_by_horizon']=data.get('by_horizon') or {}
    return out

def short_horizon_profile_for_logic(logic: str, profiles: dict | None = None) -> dict:
    row = (profiles or latest_short_horizon_profile()).get(logic) or {}
    if not row:
        return {}
    return {
        'policy': 'paper_research_short_horizon_context_only',
        'horizon_days': row.get('horizon_days', 2),
        'samples': row.get('samples'),
        'hit_1_pct': row.get('hit_1_pct'),
        'hit_1_5_pct': row.get('hit_1_5_pct'),
        'hit_2_pct': row.get('hit_2_pct'),
        'avg_max_up_pct': row.get('avg_max_up_pct'),
        'avg_final_return_pct': row.get('avg_final_return_pct'),
        'avg_target_ret_pct': row.get('avg_target_ret_pct'),
        'target_hit_pct': row.get('target_hit_pct'),
        'target_minus_1_pct_point_hit_pct': row.get('target_minus_1_pct_point_hit_pct') or row.get('target_under_1_pct_hit_pct'),
        'target_minus_1_5_pct_points_hit_pct': row.get('target_minus_1_5_pct_points_hit_pct') or row.get('target_under_1_5_pct_hit_pct'),
        'target_minus_2_pct_points_hit_pct': row.get('target_minus_2_pct_points_hit_pct') or row.get('target_under_2_pct_hit_pct'),
        'target_under_1_pct_hit_pct': row.get('target_minus_1_pct_point_hit_pct') or row.get('target_under_1_pct_hit_pct'),
        'target_under_1_5_pct_hit_pct': row.get('target_minus_1_5_pct_points_hit_pct') or row.get('target_under_1_5_pct_hit_pct'),
        'target_under_2_pct_hit_pct': row.get('target_minus_2_pct_points_hit_pct') or row.get('target_under_2_pct_hit_pct'),
        'target_or_under_2pct_pct': row.get('target_minus_2_pct_points_hit_pct') or row.get('target_or_under_2pct_pct'),
        'adjusted_target_profile': row.get('adjusted_target_profile'),
        'scalp_profile': row.get('scalp_profile'),
        'summary': row.get('summary'),
        'by_horizon': {hk: (((hv or {}).get('by_logic') or {}).get(logic) or {}) for hk, hv in ((profiles or {}).get('_by_horizon') or {}).items()} if isinstance(profiles, dict) else {},
    }

def latest_recommendation_strategy(conn: sqlite3.Connection, symbol: str) -> dict:
    """Return the previous recommendation strategy for symbol, if history exists.

    Used as a small hysteresis/tie-breaker so the displayed/audited primary
    strategy does not churn between near-equivalent signals from run to run.
    This does not override action/score; it only keeps the prior strategy label
    when its current signal remains competitive.
    """
    try:
        exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='recommendation_history'").fetchone()
        if not exists:
            return {}
        row = conn.execute(
            "SELECT run_at, action, strategy_id, score, payload_json FROM recommendation_history WHERE symbol=? ORDER BY run_at DESC LIMIT 1",
            (symbol,),
        ).fetchone()
        if not row:
            return {}
        payload = {}
        payload = decode_recommendation_payload(row['payload_json'])
        return {
            'run_at': row['run_at'],
            'action': row['action'],
            'strategy_id': row['strategy_id'] or payload.get('strategy_id') or payload.get('best_logic'),
            'score': row['score'],
            'recommendation_bucket': payload.get('recommendation_bucket') or payload.get('bucket'),
        }
    except Exception:
        return {}


def apply_best_signal_hysteresis(signals: list[dict], previous: dict, margin_points: float = 3.0) -> tuple[list[dict], dict | None]:
    """Keep the previous primary strategy when it is still close to the new best.

    The signal list is already score-sorted. If the previous strategy is within
    margin_points of the current best, promote it to index 0 to stabilize
    best_logic/strategy_id and recommendation history diffs.
    """
    if not signals or not previous.get('strategy_id'):
        return signals, None
    current_best = signals[0]
    prev_logic = previous.get('strategy_id')
    previous_signal = next((s for s in signals if s.get('logic') == prev_logic), None)
    if not previous_signal or previous_signal is current_best:
        return signals, None
    delta = round(float(current_best.get('score') or 0) - float(previous_signal.get('score') or 0), 2)
    if delta <= margin_points:
        stabilized = [previous_signal] + [s for s in signals if s is not previous_signal]
        note = {
            'previous_strategy_id': prev_logic,
            'raw_best_strategy_id': current_best.get('logic'),
            'score_delta_vs_raw_best': delta,
            'margin_points': margin_points,
            'previous_run_at': previous.get('run_at'),
        }
        return stabilized, note
    return signals, None



def smooth_recommendation_score(previous: dict, action: str, raw_score: float, max_step_points: float = 4.0) -> tuple[float, dict | None]:
    """Limit routine run-to-run score movement when action is unchanged.

    This reduces noisy history/UI diffs without changing candidate/watch/avoid
    decisions, because action gates are evaluated on the raw confidence first.
    Large real changes still move over multiple scheduled runs.
    """
    if not previous or previous.get('score') is None or previous.get('action') != action:
        return raw_score, None
    old_score = float(previous.get('score'))
    delta = round(float(raw_score) - old_score, 2)
    if abs(delta) <= max_step_points:
        return raw_score, None
    direction = 1 if delta > 0 else -1
    smoothed = round(old_score + direction * max_step_points, 2)
    return smoothed, {
        'previous_run_at': previous.get('run_at'),
        'previous_score': round(old_score, 2),
        'raw_score': round(float(raw_score), 2),
        'smoothed_score': smoothed,
        'raw_delta': delta,
        'max_step_points': max_step_points,
        'action': action,
    }

def recommend(conn, symbol: str, active_strategies: list[dict], short_horizon_profiles: dict | None = None) -> dict | None:
    rows=rows_for(conn,symbol)
    if len(rows)<120 or not active_strategies: return None
    analysis_rows, analysis_meta = analysis_rows_for_recommendation(rows, symbol)
    if len(analysis_rows)<120: return None
    close=float(analysis_rows[-1]['close'])
    latest_price_date=analysis_rows[-1]['date']
    technical_context=technical_risk_context(analysis_rows)

    def derived_supply_proxy_adjustment(ctx: dict) -> dict:
        # Weak all-candidate proxy from OBV/CMF/MFI/volume confirmation when scout has no symbol hit.
        if not ctx:
            return {'adjustment': 0.0, 'tier': 'not_available', 'reason': 'no_price_volume_proxy'}
        adj=0.0; flags=[]
        if ctx.get('volume_confirmation') is True:
            adj += 1.2; flags.append('volume_confirmation')
        if ctx.get('obv_trend') == 'rising':
            adj += 0.75; flags.append('obv_rising')
        if ctx.get('cmf20') is not None:
            try:
                cmf=float(ctx.get('cmf20'))
                if cmf >= 0.08: adj += 0.85; flags.append('positive_cmf')
                elif cmf <= -0.12: adj -= 1.0; flags.append('negative_cmf')
            except Exception: pass
        if ctx.get('mfi14') is not None:
            try:
                mfi=float(ctx.get('mfi14'))
                if 50 <= mfi <= 75: adj += 0.5; flags.append('healthy_mfi')
                elif mfi >= 85: adj -= 0.8; flags.append('overheated_mfi')
            except Exception: pass
        if ctx.get('volume_surge_vs_20d') is not None:
            try:
                vs=float(ctx.get('volume_surge_vs_20d'))
                if vs >= 1.5: adj += 0.5; flags.append('volume_surge')
                elif vs < 0.35: adj -= 0.4; flags.append('thin_volume')
            except Exception: pass
        adj=max(-1.5, min(3.2, adj))
        return {'adjustment': round(adj,2), 'tier': 'technical_supply_proxy', 'reason': 'obv_cmf_mfi_volume_confirmation_proxy_slightly_upweighted_validation_gated', 'flags': flags}
    signals=[]
    optimizer_plan=strategy_success_optimizer_plan()
    market_context = market_context_for_symbol(symbol, latest_market_context())
    mover_context = mover_context_for_symbol(symbol)
    falling_knife = falling_knife_guard(analysis_rows, mover_context)
    supply_context = supply_close_context_for_symbol(symbol)
    investor_flow_context = investor_flow_seed_context_for_symbol(symbol, conn=conn)
    kis_context = kis_market_context_for_symbol(symbol)
    market_reality = market_reality_for_symbol(symbol, load_audit_market_reality())
    supply_score_adjustment = supply_close_score_adjustment(supply_context)
    if not supply_context:
        supply_score_adjustment = derived_supply_proxy_adjustment(technical_context)
    investor_flow_adjustment = investor_flow_score_adjustment(investor_flow_context)
    combined_supply_adjustment = {**supply_score_adjustment}
    combined_supply_adjustment['base_adjustment'] = supply_score_adjustment.get('adjustment')
    combined_supply_adjustment['investor_flow_adjustment'] = investor_flow_adjustment
    combined_supply_adjustment['adjustment'] = round(float(supply_score_adjustment.get('adjustment') or 0) + float(investor_flow_adjustment.get('adjustment') or 0), 2)
    combined_supply_adjustment['combined_reason'] = 'supply_close_or_technical_proxy_plus_investor_flow_seed_validation_gated'
    blocked_edges={(x.get('logic'), x.get('symbol')): x for x in (optimizer_plan.get('blocked_logic_symbols') or [])}
    preferred_edges={(x.get('logic'), x.get('symbol')): x for x in (optimizer_plan.get('preferred_logic_symbols') or [])}
    blocked_markets={(x.get('logic'), x.get('market')): x for x in (optimizer_plan.get('blocked_logic_markets') or [])}
    preferred_markets={(x.get('logic'), x.get('market')): x for x in (optimizer_plan.get('preferred_logic_markets') or [])}
    target_adjustments={(x.get('logic'), x.get('market')): x for x in (optimizer_plan.get('target_adjustments') or [])}
    target_acceptance=target_adjustment_acceptance_map()
    symbol_market=market_of(symbol)
    audit_quality=latest_audit_quality_by_logic()
    kr_repair_context=latest_kr_audit_repair_context()
    strategy_router=load_strategy_context_router()
    fund_consensus_packet=load_fund_consensus()
    fund_symbol_consensus=fund_consensus_for_symbol(symbol, fund_consensus_packet)
    fund_recommendation_packet=load_fund_recommendation_consensus()
    fund_recommendation_consensus=fund_recommendation_consensus_for_symbol(symbol, fund_recommendation_packet)
    committee_fund_universe_packet=load_committee_fund_universe()
    committee_fund_universe=committee_fund_universe_for_symbol(symbol, committee_fund_universe_packet)
    fund_style_consensus=(fund_consensus_packet.get('summary') or {}).get('top_styles') or {}
    regime_context=(strategy_router.get('regime_context') or {}) if isinstance(strategy_router, dict) else {}
    if fund_recommendation_consensus:
        fund_style_consensus={**fund_style_consensus}
        for style, count in (fund_recommendation_consensus.get('fund_styles') or {}).items():
            fund_style_consensus[style]=float(fund_style_consensus.get(style) or 0) + float(count or 0)
    for strat in active_strategies:
        success_gate = strategy_success_gate(strat['logic'])
        repair_watch_only = False
        if not success_gate.get('recommendation_enabled', True):
            # Severe tail/EV strategies should not generate buy candidates, but keeping
            # their current signals visible as low-weight repair-watch evidence helps the
            # pipeline route validation/exit retests instead of going blind when all active
            # paper strategies are under profit guard.
            if success_gate.get('severe_tail_or_ev_guard'):
                repair_watch_only = True
            else:
                continue
        blocked_edge=blocked_edges.get((strat['logic'], symbol))
        if blocked_edge:
            continue
        market_block=blocked_markets.get((strat['logic'], symbol_market))
        market_prefer=preferred_markets.get((strat['logic'], symbol_market))
        if strat['logic'].startswith('us_') and symbol.endswith(('.KS', '.KQ')):
            continue
        if not logic_config(strat['logic']):
            continue
        sig=signal(analysis_rows, strat['logic'])
        if not sig:
            continue
        if sig['action']!='candidate_buy_zone':
            if repair_watch_only:
                # Repair-active overlays are intentionally watch/research-only.
                # Keep their current technical evidence visible so validation and
                # fund overlays have symbols to inspect, but never let this path
                # become a buy approval.
                sig=dict(sig)
                sig['repair_watch_signal'] = True
            elif fund_recommendation_consensus:
                # Top paper-fund consensus now owns first-look candidate generation.
                # A non-buy technical state is still sent to audit/critic/committee
                # as review evidence, but downstream gates must keep it watch-only
                # until validation/risk conditions pass.
                sig=dict(sig)
                sig['fund_consensus_review_signal'] = True
            else:
                continue
        target_adjustment=target_adjustments.get((strat['logic'], symbol_market))
        target_accept=target_acceptance.get((strat['logic'], symbol_market)) or {}
        target_policy=None
        if target_adjustment:
            accepted=bool(target_accept.get('accepted'))
            original_target=sig.get('target')
            scale=float(target_adjustment.get('target_scale') or 1.0)
            target_policy={'original_target':original_target,'adjusted_target':None,'target_scale':scale,'target_return_adjustment_pct_points':target_adjustment.get('target_return_adjustment_pct_points'),'target_adjustment_basis':target_adjustment.get('target_adjustment_basis'),'short_horizon_hint':target_adjustment.get('short_horizon_hint'),'source':'strategy_success_optimizer','reason':target_adjustment.get('reason'),'market':symbol_market,'samples':target_adjustment.get('samples'),'avg_excess_return_pct':target_adjustment.get('avg_excess_return_pct'),'success_rate_pct':target_adjustment.get('success_rate_pct'),'accepted':accepted,'acceptance_reason':target_accept.get('acceptance_reason') or 'missing_or_rejected_auditor_acceptance','acceptance_delta':target_accept.get('delta_vs_original')}
            if accepted and original_target and close:
                pp=target_adjustment.get('target_return_adjustment_pct_points')
                if pp is not None:
                    adjusted_target=round(float(close) * (1 + max(((float(original_target)-float(close))/float(close)*100) - float(pp), 0.0) / 100), 2)
                else:
                    adjusted_target=round(close + (float(original_target)-close)*scale, 2)
                if adjusted_target > close:
                    sig=dict(sig)
                    sig['target']=adjusted_target
                    target_policy['adjusted_target']=adjusted_target
                    target_policy['applied']=True
            elif not accepted:
                # Keep the original target. The adjustment remains visible as a rejected/provisional research proposal.
                target_policy['applied']=False
                target_policy['acceptance_status']=target_accept.get('acceptance_status') or ('rejected' if target_accept else 'audit_acceptance_missing')
                target_policy['samples_needed_for_acceptance']=target_accept.get('samples_needed_for_acceptance')
        market_profile=((strat.get('summary') or {}).get('market_profile') or {}).get(symbol_market) or {}
        avg_excess=float(market_profile.get('avg_excess_return_pct') if market_profile.get('avg_excess_return_pct') is not None else (strat.get('avg_excess_return_pct') or 0))
        excess_win=float(market_profile.get('excess_win_rate_pct') if market_profile.get('excess_win_rate_pct') is not None else ((strat.get('summary') or {}).get('excess_win_rate_pct') or 50))
        market_samples=int(market_profile.get('samples') or 0)
        market_edge_penalty=8 if market_block and market_samples >= 80 else 0
        market_edge_bonus=4 if market_prefer and market_samples >= 80 else 0
        sym_stats=symbol_validation_stats(strat, symbol)
        sym_edge=sym_stats['edge']
        # Symbol-specific validation is a risk overlay only. New symbols should not be penalized for
        # having no per-symbol samples; only clear negative evidence with enough samples should hurt.
        sample_bonus=min(3, sym_stats['samples'] * 0.08) if sym_edge > 0 else 0
        no_sample_penalty=0
        weak_symbol_penalty=8 if sym_stats['samples'] >= 5 and sym_edge < -2 and (sym_stats.get('success_rate_pct') or 100) < 35 else 0
        preferred_edge=preferred_edges.get((strat['logic'], symbol))
        preferred_bonus=5 if preferred_edge else 0
        router_decision=router_row_for(strat['logic'], strategy_router)
        router_multiplier=float(router_decision.get('score_multiplier') or 1.0)
        router_family=router_decision.get('family')
        fund_style_alignment=fund_style_context_alignment(router_family, regime_context.get('regime'), fund_style_consensus)
        fund_style_boost=float(fund_style_alignment.get('boost') or 0)
        if router_decision.get('decision') == 'deprioritize' and fund_style_alignment.get('aligned_with_regime') is False:
            router_multiplier=min(router_multiplier, 0.72)
        weight=strategy_weight(strat) * (0.25 if repair_watch_only else (0.45 if sig.get('fund_consensus_review_signal') else 1.0)) * router_multiplier
        q=audit_quality.get(strat['logic'], {})
        q_score=q.get('quality_score')
        q_penalty=0
        q_flags=set(q.get('quality_flags') or [])
        # For recommendation ranking, audit quality is a cautionary score adjustment, not a hard veto.
        # The auditor's newer trust-axis/role contract is the primary quality overlay; legacy flags
        # remain as back-compat guardrails until all downstream reports are contract-native.
        audit_score_adjustment=audit_quality_score_adjustment(q)
        repair_pair_key = f"{strat['logic']}|{symbol}".upper()
        kr_repair_quarantine = repair_pair_key in set(kr_repair_context.get('weak_logic_symbol_pairs') or [])
        kr_repair_symbol_watch = symbol.upper() in set(kr_repair_context.get('weak_symbols') or [])
        kr_repair_context_key = kr_audit_logic_context_key(strat['logic'], sig.get('reasons')).upper()
        kr_repair_context_watch = kr_repair_context_key in set(kr_repair_context.get('weak_context_keys') or [])
        kr_repair_promising = repair_pair_key in set(kr_repair_context.get('promising_logic_symbol_pairs') or [])
        buy_zone_authority_gate = {
            'buy_zone_authority': bool(q.get('buy_zone_authority', True)),
            'blockers': q.get('buy_zone_authority_blockers') or [],
            'policy': q.get('buy_zone_authority_policy') or 'audit_positive_ev_tail_and_period_gate_required_for_buy_zone_authority',
        }
        kr_repair_fund_override = bool(fund_consensus_evidence_summary(fund_recommendation_consensus).get('strong'))
        if (kr_repair_quarantine or kr_repair_symbol_watch or kr_repair_context_watch) and not kr_repair_fund_override:
            buy_zone_authority_gate['buy_zone_authority'] = False
            buy_zone_authority_gate['blockers'] = sorted(set((buy_zone_authority_gate.get('blockers') or []) + ['kr_audit_repair_quarantine']))
            buy_zone_authority_gate['policy'] = 'kr_audit_repair_quarantine_blocks_buy_zone_until_positive_retest'
        elif kr_repair_quarantine or kr_repair_symbol_watch or kr_repair_context_watch:
            buy_zone_authority_gate['kr_repair_fund_override'] = True
            buy_zone_authority_gate['kr_repair_caution'] = 'strong D-3Y fund consensus converts KR repair quarantine into validation/sizing caution; tail/disclosure/financial hard gates still apply'
            buy_zone_authority_gate['policy'] = 'fund_first_kr_repair_quarantine_caution_when_d3y_consensus_strong'
        q_penalty += float(audit_score_adjustment.get('penalty') or 0)
        if not buy_zone_authority_gate.get('buy_zone_authority'):
            q_penalty += 12
        if q.get('verdict') != 'pass': q_penalty += 2
        if q_score is not None and q_score < 45: q_penalty += 2
        if 'period_instability' in q_flags: q_penalty += 1.5
        if 'unfavorable_payoff_asymmetry' in q_flags: q_penalty += 2
        if 'recent_decay' in q_flags: q_penalty += 3
        if repair_watch_only: q_penalty += 14
        if sig.get('fund_consensus_review_signal'):
            q_penalty += 8
        if kr_repair_quarantine:
            q_penalty += 18
        elif kr_repair_context_watch:
            q_penalty += 12
        elif kr_repair_symbol_watch:
            q_penalty += 8
        if kr_repair_promising:
            q_penalty = max(0, q_penalty - 2)
        symbol_edge_component=max(-6, min(6, sym_edge*1.2)) if sym_stats['samples'] >= 5 else 0
        audit_contract_component=float(audit_score_adjustment.get('boost') or 0)
        logic_score=(max(0, sig['score']) + avg_excess*3 + (excess_win-45)*0.55 + symbol_edge_component + sample_bonus + market_edge_bonus + fund_style_boost + audit_contract_component - no_sample_penalty - weak_symbol_penalty - market_edge_penalty - q_penalty) * weight
        signals.append({'logic':strat['logic'],'score':round(logic_score,2),'raw_score':sig['score'],'target':sig['target'],'stop':sig['stop'],'avg_excess_return_pct':avg_excess,'excess_win_rate_pct':excess_win,'symbol_edge_pct':round(sym_edge,2),'symbol_samples':sym_stats['samples'],'symbol_success_rate_pct':sym_stats['success_rate_pct'],'symbol_edge_bucket':sym_stats['bucket'],'market_profile':market_profile,'market_edge_policy':{'blocked':bool(market_block),'preferred':bool(market_prefer),'penalty':market_edge_penalty,'bonus':market_edge_bonus},'target_policy':target_policy,'strategy_weight':weight,'strategy_tier':'repair_watch_only' if repair_watch_only else ('fund_consensus_review' if sig.get('fund_consensus_review_signal') else ('aggressive_research_active' if weight <= 0.35 else ('high_upside_probation' if weight < 0.5 else ('probationary' if weight < 1 else 'core')))),'fund_consensus_review_signal':bool(sig.get('fund_consensus_review_signal')),'strategy_success_gate':success_gate,'payoff_profile':(strat.get('summary') or {}).get('payoff_profile') or {},'indicator_meta':classify_indicator_logic(strat['logic']),'indicator_family':((strat.get('summary') or {}).get('payoff_profile') or {}).get('indicator_family') or classify_indicator_logic(strat['logic']).get('indicator_family'),'indicator_role':((strat.get('summary') or {}).get('payoff_profile') or {}).get('indicator_role') or classify_indicator_logic(strat['logic']).get('indicator_role'),'technical_signal_role':((strat.get('summary') or {}).get('payoff_profile') or {}).get('technical_signal_role'),'position_size_hint':((strat.get('summary') or {}).get('payoff_profile') or {}).get('position_size_hint'),'lookahead_safety':((strat.get('summary') or {}).get('payoff_profile') or {}).get('lookahead_safety'),'audit_quality':q,'audit_quality_penalty':round(q_penalty,2),'audit_quality_score_adjustment':audit_score_adjustment,'audit_buy_zone_authority_gate':buy_zone_authority_gate,'kr_audit_repair':{'pair_key':repair_pair_key,'context_key':kr_repair_context_key,'quarantined_pair':kr_repair_quarantine,'weak_symbol_watch':kr_repair_symbol_watch,'weak_context_watch':kr_repair_context_watch,'promising_low_sample':kr_repair_promising,'policy':kr_repair_context.get('policy'),'run_at':kr_repair_context.get('run_at')},'strategy_context_router':router_decision,'fund_style_context_alignment':fund_style_alignment,'fund_style_consensus_boost':fund_style_boost,'short_horizon_profile':short_horizon_profile_for_logic(strat['logic'], short_horizon_profiles),'reasons':sig['reasons']})
    disclosures, penalty=disclosure_penalty(conn, symbol)
    impact = disclosure_impact_summary(conn, symbol)
    if impact:
        disclosures.update({'impact_assessed_count': impact.get('assessed_count'), 'impact_neutral': impact.get('neutral'), 'impact_low_negative': impact.get('low_negative'), 'impact_latest_reason': impact.get('latest_reason')})
        disclosures['high'] = impact.get('high', disclosures['high'])
        disclosures['medium'] = impact.get('medium', disclosures['medium'])
        disclosures['positive'] = max(disclosures.get('positive', 0), impact.get('positive', 0))
        effective_medium = adjusted_disclosure_medium_count(disclosures)
        disclosures['effective_medium'] = effective_medium
        disclosures['medium_softened'] = effective_medium < disclosures.get('medium', 0)
        penalty = disclosures['high'] * 50 + effective_medium * 10 + (impact.get('low_negative', 0) * 3) - disclosures['positive'] * 5
    disclosures.setdefault('effective_medium', adjusted_disclosure_medium_count(disclosures))
    disclosures.setdefault('medium_softened', disclosures.get('effective_medium', disclosures.get('medium',0)) < disclosures.get('medium',0))
    corporate_action_risk = symbol_corporate_action_risk(conn, symbol)
    if corporate_action_risk.get('flagged'):
        ca_penalty = 80 if corporate_action_risk.get('severity') == 'high' else 35
        penalty += ca_penalty
        disclosures['high' if corporate_action_risk.get('severity') == 'high' else 'medium'] += corporate_action_risk.get('event_count', 1)
    financial_quality = latest_financial_quality(symbol) if symbol.endswith(('.KS', '.KQ')) else None
    financial_adjustment = float((financial_quality or {}).get('score_adjustment') or 0)
    next_trade_issue_context = next_trade_issue_context_for_symbol(symbol)
    issue_context_adjustment = float((next_trade_issue_context or {}).get('context_score_boost') or 0)
    fund_primary_source = 'fund_recommendation_consensus' if fund_recommendation_consensus else ('fund_symbol_consensus' if fund_symbol_consensus else None)
    if fund_primary_source:
        fund_weighted = float((fund_recommendation_consensus or fund_symbol_consensus).get('weighted_score') or 0)
        fund_buys = int((fund_recommendation_consensus or {}).get('buy_fund_count') or 0)
        fund_votes_for_signal = int((fund_symbol_consensus or {}).get('votes') or (fund_symbol_consensus or {}).get('vote_count') or 0)
        fund_priority_context = fund_recommendation_priority(symbol, 40) if fund_recommendation_consensus else {
            'rank': int((fund_symbol_consensus or {}).get('fund_consensus_rank') or 999),
            'weighted_score': fund_weighted,
            'buy_fund_count': 0,
            'fund_vote_count': fund_votes_for_signal,
            'priority_score': round(fund_weighted + fund_votes_for_signal * 1.2, 2),
            'primary_review_candidate': True,
            'policy': 'top_fund_symbol_consensus_primary_candidate_committee_reviewed_when_recent_buy_consensus_unavailable',
        }
        fund_signal_score = round(34.0 + min(22.0, fund_weighted * 1.25) + min(10.0, max(fund_buys, fund_votes_for_signal) * 1.2), 2)
        signals.append({
            'logic': fund_primary_source,
            'score': fund_signal_score,
            'raw_score': fund_signal_score,
            'target': round(close * 1.06, 2),
            'stop': round(close * 0.95, 2),
            'avg_excess_return_pct': 0.0,
            'excess_win_rate_pct': 55.0,
            'symbol_edge_pct': 0.0,
            'symbol_samples': 0,
            'symbol_success_rate_pct': None,
            'symbol_edge_bucket': fund_primary_source,
            'market_profile': {},
            'market_edge_policy': {'blocked': False, 'preferred': False, 'penalty': 0, 'bonus': 0},
            'target_policy': {'source': fund_primary_source, 'applied': False, 'policy': 'fund_price_consensus_may_override_targets_below'},
            'strategy_weight': max(2.6, min(5.0, 2.2 + fund_buys * 0.2)),
            'strategy_tier': 'fund_consensus_primary',
            'fund_consensus_review_signal': True,
            'strategy_success_gate': {'recommendation_enabled': True, 'high_confidence_historical': False, 'trade_eligible_strategy': False, 'tier': 'fund_consensus_primary'},
            'payoff_profile': {'class': 'fund_consensus', 'technical_signal_role': 'none'},
            'indicator_meta': {'indicator_family': 'fund_consensus', 'indicator_role': 'primary_candidate_source'},
            'indicator_family': 'fund_consensus',
            'indicator_role': 'primary_candidate_source',
            'technical_signal_role': 'none',
            'position_size_hint': 'small',
            'lookahead_safety': {'entry_timing': 'next_bar_after_signal_close', 'uses_future_data': False},
            'audit_quality': {
                'verdict': 'fund_consensus_review',
                'quality_score': 62,
                'quality_flags': [],
                'role_labels': ['fund_consensus_primary'],
                'best_use': 'primary_paper_fund_candidate_with_risk_gates',
                'fund_usage_hint': 'top paper fund buy consensus is the primary source; auxiliary validation signals are secondary guardrails',
                'trust_axes': {'return_edge': 60, 'confidence': 58, 'tail_safety': 56, 'regime_fit': 55, 'execution_reliability': 55, 'overheat_avoidance': 52, 'consistency': 58},
            },
            'audit_quality_penalty': 0.0,
            'audit_quality_score_adjustment': {'penalty': 0.0, 'boost': 0.0},
            'strategy_context_router': {'decision': 'fund_consensus_primary', 'family': 'fund_consensus'},
            'fund_style_context_alignment': fund_style_context_alignment('fund_consensus', regime_context.get('regime'), fund_style_consensus),
            'fund_style_consensus_boost': 0.0,
            'short_horizon_profile': {},
            'fund_recommendation_priority': fund_priority_context,
            'reasons': [
                f"top paper fund consensus rank {fund_priority_context.get('rank')}",
                f"source {fund_primary_source}, buy funds {fund_buys}, fund votes {fund_votes_for_signal}, weighted score {round(fund_weighted, 2)}",
                "auxiliary validation signals are secondary review guardrails, not the primary selector",
            ],
        })
    if not signals:
        return None
    signals=sorted(signals,key=lambda x:x['score'],reverse=True)
    previous_recommendation=latest_recommendation_strategy(conn, symbol)
    signals, hysteresis_note=apply_best_signal_hysteresis(signals, previous_recommendation)
    consensus=len(signals)
    weighted_consensus=round(sum(s.get('strategy_weight',1.0) for s in signals),2)
    best=signals[0]
    target_values=[s['target'] for s in signals]
    original_target_1=round(min(target_values),2)
    original_target_2=round(sum(target_values)/len(target_values),2)
    original_target_3=round(max(target_values),2)
    target_parameter_policy=load_target_return_parameter_policy()
    target_return_adjustment_pct_points=abs(float(target_parameter_policy.get('adjustment_pct_points') or -TARGET_RETURN_ADJUSTMENT_PCT_POINTS))
    market20=current_market_return(conn,symbol)
    def adjusted_target_level(original_target: float) -> float:
        if not close or not original_target:
            return original_target
        original_upside_pct = (float(original_target) / float(close) - 1) * 100
        adjusted_upside_pct = max(original_upside_pct - target_return_adjustment_pct_points, 0.0)
        return round(float(close) * (1 + adjusted_upside_pct / 100), 2)
    def first_take_profit_level(original_target: float) -> tuple[float, dict]:
        if not close or not original_target:
            return original_target, {'policy': 'first_take_profit_unavailable'}
        adjusted_final = adjusted_target_level(original_target)
        adjusted_upside_pct = max((float(adjusted_final) / float(close) - 1) * 100, 0.0)
        overheated = bool((technical_context or {}).get('overheated_chase_risk')) or (market20 is not None and market20 >= 8)
        high_volatility = (technical_context or {}).get('atr_bucket') == 'high'
        if symbol_market == 'KR':
            cap_pct = 6.0
            floor_pct = 3.0
        else:
            cap_pct = 5.5
            floor_pct = 2.5
        posture = 'balanced_partial_profit'
        if overheated or high_volatility:
            cap_pct -= 1.0
            floor_pct -= 0.5
            posture = 'defensive_partial_profit'
        elif weighted_consensus >= 3:
            cap_pct += 1.5
            posture = 'supported_partial_profit'
        cap_pct = max(floor_pct, cap_pct)
        first_upside_pct = min(adjusted_upside_pct, cap_pct)
        if adjusted_upside_pct >= floor_pct:
            first_upside_pct = max(floor_pct, first_upside_pct)
        first_target = round(float(close) * (1 + first_upside_pct / 100), 2)
        adjusted_mid_target = adjusted_target_level(original_target_2)
        if adjusted_mid_target:
            first_target = min(first_target, adjusted_mid_target)
        return first_target, {
            'policy': 'partial_profit_cap_before_20d_final_target',
            'posture': posture,
            'cap_pct': round(cap_pct, 2),
            'floor_pct': round(floor_pct, 2),
            'adjusted_final_upside_pct': round(adjusted_upside_pct, 2),
            'selected_upside_pct': round(first_upside_pct, 2),
            'overheated_or_market_hot': bool(overheated),
            'high_volatility': bool(high_volatility),
            'reason': '1차실현가는 최종 20거래일 목표가 아니라 부분 실현 기준이므로 과열/변동성에서는 낮은 캡을 적용',
        }
    target_2=adjusted_target_level(original_target_2)
    target_3=adjusted_target_level(original_target_3)
    target_1, first_take_profit_policy = first_take_profit_level(original_target_1)
    tight_stop=round(max(s['stop'] for s in signals),2)
    fund_price_consensus = fund_price_consensus_for_symbol(symbol, fund_recommendation_consensus, load_fund_performance_evaluator(), close)
    target_1, target_2, target_3, tight_stop, fund_price_adjustment = apply_fund_price_consensus(close, target_1, target_2, target_3, tight_stop, fund_price_consensus)
    target_1 = normalize_recommendation_price(symbol, target_1)
    target_2 = normalize_recommendation_price(symbol, target_2)
    target_3 = normalize_recommendation_price(symbol, target_3)
    tight_stop = normalize_recommendation_price(symbol, tight_stop)
    original_target_1 = normalize_recommendation_price(symbol, original_target_1)
    original_target_2 = normalize_recommendation_price(symbol, original_target_2)
    original_target_3 = normalize_recommendation_price(symbol, original_target_3)
    if isinstance(fund_price_consensus, dict):
        for price_key in ('latest_buy_price_median', 'entry_price_median', 'entry_anchor_price', 'target_median', 'stop_median'):
            if fund_price_consensus.get(price_key) is not None:
                fund_price_consensus[price_key] = normalize_recommendation_price(symbol, fund_price_consensus.get(price_key))
        for adjustment in fund_price_adjustment.get('adjustments') or []:
            if adjustment.get('field') == 'targets':
                if adjustment.get('old'):
                    adjustment['old'] = tuple(normalize_recommendation_price(symbol, v) for v in adjustment.get('old'))
                if adjustment.get('new'):
                    adjustment['new'] = tuple(normalize_recommendation_price(symbol, v) for v in adjustment.get('new'))
            elif adjustment.get('field') == 'stop_reference':
                if adjustment.get('old') is not None:
                    adjustment['old'] = normalize_recommendation_price(symbol, adjustment.get('old'))
                if adjustment.get('new') is not None:
                    adjustment['new'] = normalize_recommendation_price(symbol, adjustment.get('new'))
    if fund_price_adjustment.get('applied'):
        first_take_profit_policy = {
            **first_take_profit_policy,
            'fund_price_consensus_applied': True,
            'fund_price_consensus_policy': fund_price_adjustment.get('policy'),
            'fund_target_median': fund_price_consensus.get('target_median'),
            'fund_stop_median': fund_price_consensus.get('stop_median'),
            'reason': '1차 실현가/최종 목표/손절 기준을 고수익 paper fund 보유 가격 합의에 맞춰 재보정',
        }
    if fund_price_adjustment.get('applied'):
        target_price_source = 'fund_price_consensus'
        target_price_source_label = '고수익 paper fund 보유 가격 합의'
    elif fund_price_consensus.get('fund_stop_breached'):
        target_price_source = 'strategy_price_model_fund_consensus_invalidated'
        target_price_source_label = '전략 가격 모델 (fund stop 이탈로 fund 가격 합의 제외)'
    else:
        target_price_source = 'strategy_price_model'
        target_price_source_label = '전략 가격 모델'
    top_signals = signals[:5]
    fund_consensus_review_candidate = bool(fund_recommendation_consensus or fund_symbol_consensus)
    fund_consensus_evidence = fund_consensus_evidence_summary(fund_recommendation_consensus)
    for signal_row in top_signals:
        for price_key in ('target', 'stop'):
            if signal_row.get(price_key) is not None:
                signal_row[price_key] = normalize_recommendation_price(symbol, signal_row.get(price_key))
        target_policy = signal_row.get('target_policy')
        if isinstance(target_policy, dict):
            for price_key in ('original_target', 'adjusted_target'):
                if target_policy.get(price_key) is not None:
                    target_policy[price_key] = normalize_recommendation_price(symbol, target_policy.get(price_key))
    total_symbol_samples=sum(s.get('symbol_samples') or 0 for s in top_signals)
    positive_symbol_edges = [s for s in top_signals if s.get('symbol_edge_pct', 0) > 0]
    audit_contract = recommendation_audit_contract(top_signals, (strategy_router.get('regime_context') or {}))
    audit_contract_axes = audit_contract.get('trust_axes') or {}
    audit_contract_supportive = (
        (audit_contract.get('primary_label') or {}).get('kind') == 'good'
        or 'risk_adjusted_candidate' in set(audit_contract.get('role_labels') or [])
        or (
            float(audit_contract_axes.get('return_edge') or 0) >= 58
            and float(audit_contract_axes.get('tail_safety') or 0) >= 58
            and float(audit_contract_axes.get('confidence') or 0) >= 58
        )
    )
    # Per-symbol samples are useful context, not a prerequisite for current recommendations.
    symbol_sample_bonus=min(3, total_symbol_samples * 0.02) if positive_symbol_edges else 0
    indicator_risk_penalty=0
    indicator_guard_flags=[]
    if technical_context:
        if technical_context.get('trend_strength') == 'weak':
            indicator_risk_penalty += 4
            indicator_guard_flags.append('weak_adx_trend_strength')
        if technical_context.get('atr_bucket') == 'high':
            indicator_risk_penalty += 5
            indicator_guard_flags.append('high_atr_volatility')
        if technical_context.get('volume_confirmation') is False:
            indicator_risk_penalty += 3
            indicator_guard_flags.append('missing_obv_cmf_mfi_volume_confirmation')
        if technical_context.get('overheated_chase_risk'):
            indicator_risk_penalty += float(technical_context.get('chasing_penalty') or 8)
            indicator_guard_flags.append('overheated_momentum_chase_risk')
    theme_reality_risk = manual_theme_reality_risk(symbol, technical_context=technical_context)
    if theme_reality_risk.get('applied'):
        indicator_risk_penalty += float(theme_reality_risk.get('penalty') or 0)
        indicator_guard_flags.extend(theme_reality_risk.get('flags') or [])
    policy=recommendation_policy()
    aggressive_org = policy.get('profile') == 'aggressive_growth_research'
    mover_directional_adjustment = float((mover_context or {}).get('directional_score_adjustment') or (mover_context or {}).get('context_score_boost') or 0)
    daily_directional_adjustment = float((falling_knife or {}).get('directional_score_adjustment') or 0)
    directional_score_adjustment = min(mover_directional_adjustment, daily_directional_adjustment) if daily_directional_adjustment < 0 else mover_directional_adjustment
    market_context_boost = float((market_context or {}).get('context_score_boost') or 0) + directional_score_adjustment + issue_context_adjustment
    fund_consensus_boost = min(8.0, float((fund_symbol_consensus or {}).get('weighted_score') or 0) * 1.2)
    fund_recommendation_boost = fund_recommendation_score_boost(fund_recommendation_consensus)
    committee_vector = committee_fund_universe.get('committee_support_vector') or {}
    committee_portfolio = committee_fund_universe.get('portfolio_construction') or {}
    committee_intersection_boost = min(7.0, max(0, len(committee_fund_universe.get('strong_committees') or []) - 1) * 2.5)
    committee_portfolio_penalty = float(committee_portfolio.get('net_portfolio_penalty') or committee_fund_universe.get('portfolio_overlap_penalty') or 0)
    committee_universe_boost = round(min(10.0, float(committee_fund_universe.get('committee_universe_score') or 0) * 0.08 + committee_intersection_boost), 2)
    fund_recommendation_priority_context = best.get('fund_recommendation_priority') or fund_recommendation_priority(symbol, 40)
    best_summary = best.get('summary') or best.get('strategy_success_gate') or {}
    strategy_quality_tier = best_summary.get('quality_tier') or best_summary.get('active_tier') or ('tail_risk_limited' if best_summary.get('severe_tail_or_ev_guard') else None) or ('quality_active' if best_summary.get('quality_active') else None) or ('research_active' if (best_summary.get('tier') == 'research_only' or best_summary.get('trade_eligible_strategy') is False) else 'unknown')
    quality_tier_penalty = 0.0
    if strategy_quality_tier == 'research_active':
        quality_tier_penalty = 4.0
    elif strategy_quality_tier == 'tail_risk_limited':
        quality_tier_penalty = 8.0
    confidence=round(min(100, max(0, 26 + best['score']*0.52 + weighted_consensus*3.5 + symbol_sample_bonus - penalty + financial_adjustment - indicator_risk_penalty + market_context_boost + fund_consensus_boost + fund_recommendation_boost + committee_universe_boost + float(combined_supply_adjustment.get('adjustment') or 0) - quality_tier_penalty)),2)
    action='watch'
    effective_medium = int(disclosures.get('effective_medium', disclosures.get('medium', 0)) or 0)
    if confidence>=policy['candidate_threshold'] and disclosures['high']==0 and effective_medium<2 and financial_adjustment > -15:
        action='candidate_buy_zone'
    if disclosures['high']>0 or effective_medium>=3:
        action='avoid'
    if financial_adjustment <= -20:
        action='avoid'
    elif financial_adjustment <= -15 and action == 'candidate_buy_zone':
        action='watch'
    if falling_knife.get('quarantine') and action == 'candidate_buy_zone':
        action='watch'

    audit_hard_downgrade_signals = [
        s for s in top_signals
        if (s.get('audit_quality') or {}).get('quality_score') is not None
        and float((s.get('audit_quality') or {}).get('quality_score') or 0) < 45
        and {'no_positive_average_excess', 'negative_expected_excess_value'}.issubset(
            set((s.get('audit_quality') or {}).get('quality_flags') or [])
        )
    ]
    if action == 'candidate_buy_zone' and audit_hard_downgrade_signals:
        action='watch'
    raw_audit_authority_block_signals = [
        s for s in top_signals
        if not (s.get('audit_buy_zone_authority_gate') or {}).get('buy_zone_authority', True)
    ]
    tail_kill_signals = [
        s for s in top_signals
        if (s.get('audit_quality') or {}).get('expected_excess_value') is not None
        and float((s.get('audit_quality') or {}).get('expected_excess_value') or 0) < -3
        and (s.get('audit_quality') or {}).get('p10_excess') is not None
        and float((s.get('audit_quality') or {}).get('p10_excess') or 0) < -10
    ]
    fund_first_audit_authority = fund_first_audit_authority_profile(
        fund_consensus_evidence,
        raw_audit_authority_block_signals,
        disclosures,
        effective_medium,
        financial_adjustment,
        fund_price_consensus,
        tail_kill_signals,
    )
    if fund_first_audit_authority.get('applies'):
        audit_authority_block_signals = [
            s for s in raw_audit_authority_block_signals
            if set(((s.get('audit_buy_zone_authority_gate') or {}).get('blockers') or [])) - {'negative_expected_excess_value', 'no_authorized_audit_context'}
        ]
    else:
        audit_authority_block_signals = raw_audit_authority_block_signals
    if action == 'candidate_buy_zone' and audit_authority_block_signals:
        action='watch'
    if action == 'candidate_buy_zone' and any((s.get('strategy_success_gate') or {}).get('severe_tail_or_ev_guard') for s in top_signals):
        action='watch'
    role_avoid_signals = [
        s for s in top_signals
        if (s.get('audit_quality') or {}).get('best_use') == 'avoid_or_small_research_weight'
        or 'left_tail_risk' in set((s.get('audit_quality') or {}).get('role_labels') or [])
    ]
    thin_no_edge = total_symbol_samples < 10 and len(positive_symbol_edges) <= 0
    profit_guard_notes=[]
    if action == 'candidate_buy_zone' and tail_kill_signals:
        action='watch'
        profit_guard_notes.append('수익률 개선 게이트: 기대초과수익/좌측꼬리 동시 악화 전략은 buy 후보에서 watch로 강등')
    if action == 'candidate_buy_zone' and role_avoid_signals:
        action='watch'
        profit_guard_notes.append('전략 역할 게이트: Audit 역할 라벨이 회피/좌측꼬리 위험이면 buy 후보에서 watch로 강등')
    if action == 'candidate_buy_zone' and thin_no_edge:
        action='watch'
        profit_guard_notes.append('수익률 개선 게이트: 종목별 조건 라벨 부족 + 양수 edge 없음 → 검증 우선')
    if action == 'candidate_buy_zone' and technical_context:
        if technical_context.get('trend_strength') == 'weak' and technical_context.get('volume_confirmation') is False:
            action='watch'
        elif technical_context.get('atr_bucket') == 'high' and technical_context.get('trend_strength') == 'weak':
            action='watch'
        elif technical_context.get('overheated_chase_risk') and confidence < policy['candidate_threshold'] + 8:
            action='watch'

    avg_active_excess = round(sum(s['avg_excess_return_pct'] for s in top_signals) / len(top_signals), 2)
    avg_excess_win = round(sum(s['excess_win_rate_pct'] for s in top_signals) / len(top_signals), 2)
    if fund_recommendation_consensus:
        reasons=[
            f"고수익 paper fund 합의가 1차 선정 근거이며 보조 검증 신호 {consensus}개(가중 {weighted_consensus})는 리스크 확인용으로만 반영",
            f"보조 신호의 시장 대비 성과 {avg_active_excess}%는 후보 유지/보류 판단의 참고값으로만 사용",
            f"선정 모델: Fund consensus · 보조 라벨: {logic_label(best['logic'])}",
        ]
    else:
        reasons=[
            f"활성 전략 {consensus}개(가중 합의 {weighted_consensus})가 현재 관심 매수 구간으로 판단",
            f"상위 전략 평균 초과수익 {avg_active_excess}%는 보조 랭킹 근거로만 반영",
            f"대표 전략: {logic_label(best['logic'])} · 전략 신뢰/국면 라벨 기준으로 해석",
        ]
    if positive_symbol_edges:
        reasons.append(f"전략/종목 관측치 {len(positive_symbol_edges)}개는 사후 학습용")
    for rr in best.get('reasons', [])[:3]: reasons.append(korean_reason(rr))
    if market20 is not None: reasons.append(f"벤치마크 20일 수익률 {market20}% 대비 현재 신호 확인")
    if disclosures['high'] or disclosures['medium'] or disclosures['positive']:
        reasons.append(f"공시 리스크 H:{disclosures['high']} M:{disclosures['medium']} 긍정:{disclosures['positive']}")
    if financial_quality:
        fq_bits = []
        if financial_quality.get('supports'):
            fq_bits.append('지원: ' + ', '.join(financial_quality['supports'][:2]))
        if financial_quality.get('warnings'):
            fq_bits.append('경고: ' + ', '.join(financial_quality['warnings'][:2]))
        if fq_bits:
            reasons.append('재무 품질 ' + ' / '.join(fq_bits))
    fund_votes = int((fund_symbol_consensus or {}).get('votes') or (fund_symbol_consensus or {}).get('vote_count') or 0)
    if fund_votes:
        reasons.append(f"Fund evidence 지지 {fund_votes}표 · 가중점수 {round(float((fund_symbol_consensus or {}).get('weighted_score') or 0),2)} · 판단 보조점수 {fund_consensus_boost:+.1f}")
    if fund_recommendation_consensus:
        reasons.append(f"고수익 paper fund 매수 합의 {int(fund_recommendation_consensus.get('buy_fund_count') or 0)}표 · 가중점수 {round(float(fund_recommendation_consensus.get('weighted_score') or 0),2)} · 후보 가중치 {fund_recommendation_boost:+.1f}")
    if committee_fund_universe:
        reasons.append(f"위원회 fund universe {committee_fund_universe.get('committee_support_kind')} · 점수 {round(float(committee_fund_universe.get('committee_universe_score') or 0), 2)} · 교집합 {', '.join(committee_fund_universe.get('strong_committees') or []) or '-'}")
        if committee_portfolio:
            reasons.append(f"포트폴리오 조합: sector {committee_portfolio.get('sector')} · style {committee_portfolio.get('dominant_style')} · 중복패널티 {committee_portfolio.get('net_portfolio_penalty')} · 분산보너스 {committee_portfolio.get('diversification_bonus')}")
    elif action == 'candidate_buy_zone' and not fund_votes:
        reasons.append('Fund evidence 지지는 아직 없음 · 단독 차단 사유는 아니지만 추가 확인 대상으로 표시')
    if supply_context:
        supply_adj=float(combined_supply_adjustment.get('adjustment') or 0)
        reasons.append(supply_close_plain_text(supply_context) + (f" · 수급/거래주체 판단 보조점수 {supply_adj:+.1f}" if supply_adj else ''))
    for kis_note in kis_context_summary(kis_context)[:2]:
        reasons.append(kis_note)
    session_labels = {'post_market': '애프터마켓 기준가', 'pre_market': '프리마켓 기준가', 'nxt_after_market': 'NXT 애프터마켓 기준가', 'nxt_pre_market': 'NXT 프리마켓 기준가', 'nxt_main_market': 'NXT 메인마켓 기준가'}
    session_label = session_labels.get(analysis_meta.get('reference_session'), '정규장 기준가')
    risk_notes=[f"분석 기준가: {session_label}({latest_price_date}) · 실시간 주문/체결 지시 아님"]
    if falling_knife.get('quarantine'):
        risk_notes.insert(0, f"급락 격리: 관측수익률 {falling_knife.get('worst_observed_return_pct')}% · 최소 {falling_knife.get('cooldown_sessions')}세션 연구 관찰군으로 분리")
    elif falling_knife.get('active'):
        risk_notes.insert(0, f"급락 경고: 관측수익률 {falling_knife.get('worst_observed_return_pct')}% · 방향성 점수 {falling_knife.get('directional_score_adjustment'):+.1f}")
    if kis_context.get('sellside_opinion'):
        risk_notes.append('KIS 외부 투자의견은 내부 fund/strategy 근거와 분리된 상충/검증 context로만 사용')
    if kis_context.get('risk_context'):
        risk_notes.append('KIS 공매도/신용 등 리스크 context는 caution/tail-risk guard 전용')
    if disclosures['high'] == 0 and effective_medium < 2:
        risk_notes.append('최근 고위험 공시 필터 통과')
        if disclosures.get('medium_softened'):
            risk_notes.append(f"공시 영향평가 반영: 반복/중립 medium {disclosures.get('medium',0)}건을 effective {effective_medium}건으로 완화")
    else:
        risk_notes.append('공시 리스크로 보수적 판단 필요')
    if market20 is not None and market20 < -5:
        risk_notes.append('벤치마크 단기 약세 구간')
    if market_reality and market_reality.get('avg_excess_return_pct') is not None:
        avg_market_excess=float(market_reality.get('avg_excess_return_pct') or 0)
        if avg_market_excess <= 0:
            risk_notes.append(f"시장 전체 audit 기준 평균 초과수익 {avg_market_excess:.2f}% · 일부 추천/최근 모멘텀 과대해석 금지")
        else:
            risk_notes.append(f"시장 전체 audit 기준 평균 초과수익 {avg_market_excess:.2f}% · 표본/꼬리위험 확인 후 해석")
    if strategy_quality_tier in ('research_active','tail_risk_limited'):
        risk_notes.append(f'보조 검증 품질 티어: {strategy_quality_tier} · tail-risk 개선 전까지 research 가중치 제한')
    if any((s.get('strategy_success_gate') or {}).get('severe_tail_or_ev_guard') for s in top_signals):
        risk_notes.append('수익률 개선 모드: severe tail/negative EV 보조 검증 신호는 repair-watch 전용이며 buy 후보로 승격 금지')
    for note in reversed(profit_guard_notes if 'profit_guard_notes' in locals() else []):
        if note not in risk_notes:
            risk_notes.insert(0, note)
    if mover_context:
        risk_notes.append(f"금일 mover/shock seed: {mover_context.get('direction')} {mover_context.get('change_pct')}% · {mover_context.get('data_timing')} · 추천/승격은 검증 우선순위에만 반영")
    if fund_votes:
        risk_notes.append(f"Fund evidence는 추천 판단 보조근거로 반영됨: votes {fund_votes}, weighted_score {round(float((fund_symbol_consensus or {}).get('weighted_score') or 0),2)}, boost {fund_consensus_boost:+.1f}")
    if fund_recommendation_consensus:
        risk_notes.append(f"고수익 paper fund 합의는 후보 universe와 점수에 반영됨: buy_funds {int(fund_recommendation_consensus.get('buy_fund_count') or 0)}, weighted_score {round(float(fund_recommendation_consensus.get('weighted_score') or 0),2)}, boost {fund_recommendation_boost:+.1f}; 단 audit/critic/risk/committee 차단은 우회하지 않음")
    if committee_portfolio:
        pc_bits=[]
        if committee_portfolio.get('sector_candidate_count'):
            pc_bits.append(f"sector {committee_portfolio.get('sector')} 후보 {committee_portfolio.get('sector_candidate_count')}개")
        if committee_portfolio.get('dominant_style_candidate_count'):
            pc_bits.append(f"style {committee_portfolio.get('dominant_style')} 후보 {committee_portfolio.get('dominant_style_candidate_count')}개")
        if committee_portfolio.get('themes'):
            pc_bits.append('theme ' + ', '.join((t.get('label') or t.get('theme') or '-') for t in committee_portfolio.get('themes', [])[:2]))
        if pc_bits:
            risk_notes.append('포트폴리오 조합 점검: ' + ' · '.join(pc_bits) + f" · net penalty {committee_portfolio.get('net_portfolio_penalty')}")
    if not fund_votes and not fund_recommendation_consensus:
        risk_notes.append('Fund evidence: 해당 종목 fund consensus 지지 없음/미성숙 · 전략/audit 근거 우선')
    if supply_context:
        risk_notes.append(supply_close_plain_text(supply_context) + ' · 수급/거래주체 evidence를 추천 판단 보조근거로 반영')
    else:
        adj=float(combined_supply_adjustment.get('adjustment') or 0)
        note='거래주체/수급 설명: 외국인·기관·개인 순매수 데이터 미연동, 현재는 OBV/CMF/MFI/거래량 proxy만 약하게 점수 반영'
        if adj:
            note += f'({adj:+.1f})'
        risk_notes.append(note)
    if market_context:
        if market_context.get('impact_score', 0) >= 62:
            risk_notes.append(f"시장 선행 이슈: {market_context.get('label') or market_context.get('theme')} · {market_context.get('summary') or '관련 종목에 긍정 컨텍스트'} · 점수보정 +{market_context.get('context_score_boost',0)}")
        if market_context.get('gap_chase_risk') in ('high_chase_risk', 'moderate_chase_risk'):
            risk_notes.append('갭상승 추격 리스크: 장 초반 급등 시 관망 우선')
    if technical_context:
        if technical_context.get('trend_strength') == 'weak':
            risk_notes.append('ADX 추세강도 약함: 기술지표 신호 과신 금지')
        if technical_context.get('atr_bucket') == 'high':
            risk_notes.append('ATR 변동성 높음: 포지션 사이즈 축소 우선')
        if not technical_context.get('volume_confirmation'):
            risk_notes.append('거래량 확인 미흡: OBV/CMF/MFI 보조 확인 부족')
        if technical_context.get('overheated_chase_risk'):
            risk_notes.append(f"단기 과열 추격 리스크: 5일 {technical_context.get('return_5d_pct')}%, 20일 {technical_context.get('return_20d_pct')}%, 20일 고점 근접 {technical_context.get('near_20d_high_pct')}% · 모멘텀 신호는 유지하되 추격매수 감점")
    if consensus < 3:
        risk_notes.append('보조 검증 신호 수가 낮아 관찰 필요')
    weak_quality_signals=[s for s in top_signals if (s.get('audit_quality') or {}).get('verdict') != 'pass']
    if weak_quality_signals:
        risk_notes.append('보조 검증 품질 주의: ' + ', '.join(sorted({logic_label(s['logic']) for s in weak_quality_signals})[:3]))
    if audit_hard_downgrade_signals:
        risk_notes.insert(0, '관망 이유: 감사 품질 저하 전략 포함')
    if audit_authority_block_signals:
        blocked = sorted({b for s in audit_authority_block_signals for b in ((s.get('audit_buy_zone_authority_gate') or {}).get('blockers') or [])})
        risk_notes.insert(0, '관망 이유: 감사 제안 반영 - buy-zone 권한 차단(' + ', '.join(blocked[:4]) + ')')
    if corporate_action_risk.get('flagged'):
        risk_notes.insert(0, '기업행위/거래정지 공시 감지: ' + ', '.join(corporate_action_risk.get('keywords') or []))
        action='watch'
    if financial_quality:
        if financial_quality.get('warnings'):
            risk_notes.append('재무 경고: ' + ', '.join(financial_quality['warnings'][:3]))
        elif financial_quality.get('supports'):
            risk_notes.append('재무 품질 확인: ' + ', '.join(financial_quality['supports'][:2]))
    upside_1_pct = pct(target_1,close)
    upside_2_pct = pct(target_2,close)
    upside_3_pct = pct(target_3,close)
    downside_stop_pct = pct(tight_stop,close)
    original_upside_1_pct = pct(original_target_1,close)
    original_upside_2_pct = pct(original_target_2,close)
    original_upside_3_pct = pct(original_target_3,close)
    target_return_adjustment={
        'policy':'paper_research_target_return_parameter_arm_validation_gated',
        'adjustment_pct_points': -target_return_adjustment_pct_points,
        'basis':target_parameter_policy.get('basis') or 'target_return_parameter_arm_default',
        'source':target_parameter_policy.get('source'),
        'meta_decision':target_parameter_policy.get('decision'),
        'meta_run_at':target_parameter_policy.get('meta_run_at'),
        'candidate_adjustments':target_parameter_policy.get('candidate_adjustments') or [],
        'parameter_arms':'-2.0,-1.5,-1.0,-0.5,0.0',
        'note':'장기 목표수익률 보정치는 전략 파라미터 arm으로 취급하며, 수익률 개선 메타 에이전트가 paper outcome 기반으로 후보 보정치를 비교/제안합니다.',
    }
    short_target_policy={
        'policy':'paper_research_optimizer_controlled_target_adjustment',
        'basis':'strategy_success_optimizer_with_short_horizon_profit_profile_reference',
        'note':f"장기 목표수익률 기본 보정({-target_return_adjustment_pct_points}%p)은 적용하되, 추가 보정은 수익률 개선 게이트가 short-horizon 근거와 auditor acceptance를 참고해 조정합니다.",
    }
    short_profiles=[s.get('short_horizon_profile') or {} for s in top_signals if (s.get('short_horizon_profile') or {}).get('samples')]
    short_horizon_profile={}
    if short_profiles:
        total_sp=sum(int(x.get('samples') or 0) for x in short_profiles) or 1
        def wsp(key):
            vals=[(float(x.get(key) or 0), int(x.get('samples') or 0)) for x in short_profiles if x.get(key) is not None]
            return round(sum(v*n for v,n in vals)/sum(n for _,n in vals),2) if vals and sum(n for _,n in vals) else None
        hit15=wsp('hit_1_5_pct')
        adjusted2=wsp('target_minus_2_pct_points_hit_pct') or wsp('target_under_2_pct_hit_pct') or wsp('target_or_under_2pct_pct')
        short_horizon_profile={
            'policy':'paper_research_adjusted_target_context_only',
            'horizon_days':2,
            'sample_count':total_sp,
            'hit_1_pct':wsp('hit_1_pct'),
            'hit_1_5_pct':hit15,
            'hit_2_pct':wsp('hit_2_pct'),
            'target_hit_pct':wsp('target_hit_pct'),
            'target_minus_1_pct_point_hit_pct':wsp('target_minus_1_pct_point_hit_pct') or wsp('target_under_1_pct_hit_pct'),
            'target_minus_1_5_pct_points_hit_pct':wsp('target_minus_1_5_pct_points_hit_pct') or wsp('target_under_1_5_pct_hit_pct'),
            'target_minus_2_pct_points_hit_pct':adjusted2,
            'target_under_1_pct_hit_pct':wsp('target_minus_1_pct_point_hit_pct') or wsp('target_under_1_pct_hit_pct'),
            'target_under_1_5_pct_hit_pct':wsp('target_minus_1_5_pct_points_hit_pct') or wsp('target_under_1_5_pct_hit_pct'),
            'target_under_2_pct_hit_pct':adjusted2,
            'target_or_under_2pct_pct':adjusted2,
            'avg_max_up_pct':wsp('avg_max_up_pct'),
            'avg_final_return_pct':wsp('avg_final_return_pct'),
            'avg_target_ret_pct':wsp('avg_target_ret_pct'),
            'profile':'strong_adjusted_target_touch' if (adjusted2 is not None and adjusted2 >= 50) else ('watch_adjusted_target_touch' if (adjusted2 is not None and adjusted2 >= 25) else 'weak_adjusted_target_touch'),
            'by_horizon': {},
            'note':'장기 목표1 수익률에서 -2/-1.5/-1%p 낮춘 1~2거래일 보정 참고선; 실거래/주문 지시 아님',
        }
        horizon_keys=sorted({hk for sp in short_profiles for hk in ((sp.get('by_horizon') or {}).keys())}, key=lambda x:int(x) if str(x).isdigit() else 999)
        for hk in horizon_keys:
            h_profiles=[(sp.get('by_horizon') or {}).get(hk) or {} for sp in short_profiles if ((sp.get('by_horizon') or {}).get(hk) or {}).get('samples')]
            if not h_profiles: continue
            total_h=sum(int(x.get('samples') or 0) for x in h_profiles) or 1
            def hwsp(key):
                vals=[(float(x.get(key) or 0), int(x.get('samples') or 0)) for x in h_profiles if x.get(key) is not None]
                return round(sum(v*n for v,n in vals)/sum(n for _,n in vals),2) if vals and sum(n for _,n in vals) else None
            h_adj=hwsp('target_minus_2_pct_points_hit_pct') or hwsp('target_under_2_pct_hit_pct') or hwsp('target_or_under_2pct_pct')
            short_horizon_profile['by_horizon'][hk]={
                'horizon_days': int(hk) if str(hk).isdigit() else hk,
                'sample_count': total_h,
                'target_hit_pct': hwsp('target_hit_pct'),
                'target_minus_1_pct_point_hit_pct': hwsp('target_minus_1_pct_point_hit_pct') or hwsp('target_under_1_pct_hit_pct'),
                'target_minus_1_5_pct_points_hit_pct': hwsp('target_minus_1_5_pct_points_hit_pct') or hwsp('target_under_1_5_pct_hit_pct'),
                'target_minus_2_pct_points_hit_pct': h_adj,
                'avg_max_up_pct': hwsp('avg_max_up_pct'),
                'avg_final_return_pct': hwsp('avg_final_return_pct'),
                'profile': 'strong_adjusted_target_touch' if (h_adj is not None and h_adj >= 50) else ('watch_adjusted_target_touch' if (h_adj is not None and h_adj >= 25) else 'weak_adjusted_target_touch'),
            }
    high_confidence_count=sum(1 for s in top_signals if (s.get('strategy_success_gate') or {}).get('high_confidence_historical'))
    technical_support_signals=[s for s in top_signals if (s.get('payoff_profile') or {}).get('class') in ('asymmetric_alpha','fragile_alpha') or str(s.get('logic','')).startswith('technical_')]
    asymmetric_alpha_signals=[s for s in top_signals if (s.get('payoff_profile') or {}).get('class') == 'asymmetric_alpha']
    aggressive_research_count=sum(1 for s in top_signals if s.get('strategy_tier') == 'aggressive_research_active')
    research_quality_ok = (
        confidence >= policy['research_candidate_threshold']
        and weighted_consensus >= policy['research_weighted_consensus_min']
        and (avg_excess_win >= policy['research_excess_win_min'] or audit_contract_supportive or fund_consensus_review_candidate)
        and disclosures['high'] == 0
        and effective_medium < 2
        and financial_adjustment > -15
    )
    if technical_support_signals:
        risk_notes.append('기술지표 역할: 단독 매수 근거가 아니라 비대칭 보조 알파/컨텍스트로만 사용')
    if action == 'candidate_buy_zone' and high_confidence_count == 0:
        aggressive_research_ok = aggressive_org and policy.get('allow_aggressive_research_candidate') and aggressive_research_count > 0 and confidence >= policy['candidate_threshold'] and weighted_consensus >= 1.0
        if research_quality_ok and not (technical_support_signals and len(technical_support_signals) == len(top_signals)):
            risk_notes.insert(0, '주의: 고신뢰 과거이력검증 전략은 없지만, 현 신호/전략합의/종목별 edge가 충분해 research candidate로 유지')
        elif aggressive_research_ok:
            risk_notes.insert(0, '공격형 조직모드: 고신뢰 검증 전이지만 paper-only aggressive research candidate로 노출')
        else:
            action='watch'
            risk_notes.insert(0, '관망 이유: 고신뢰 과거이력검증 전략 부재 또는 기술지표 보조 알파 단독 신호')

    raw_confidence=confidence
    confidence, score_smoothing_note=smooth_recommendation_score(previous_recommendation, action, raw_confidence)
    if score_smoothing_note:
        risk_notes.append(f"점수 안정화 적용: 원점수 {score_smoothing_note['raw_score']} → 표시점수 {score_smoothing_note['smoothed_score']}")
    watch_reason=explain_decision(action, confidence, consensus, disclosures, financial_quality, market20, total_symbol_samples, positive_symbol_edges, avg_excess_win, upside_1_pct, downside_stop_pct)
    if action == 'watch' and watch_reason.get('primary') and not any(n.startswith('관망 이유:') for n in risk_notes):
        risk_notes.insert(0, '관망 이유: ' + watch_reason['primary'])
    entry_plan = build_entry_plan(symbol, close, target_1, tight_stop, technical_context, action, fund_price_consensus)
    risk_notes.append(
        f"목표매입가 제안: {fmt_price_value(symbol, entry_plan.get('target_buy_price'))} 이하 중심, 허용상단 {fmt_price_value(symbol, entry_plan.get('acceptable_entry_upper'))}, "
        f"{entry_plan.get('chase_above_price')} 초과 추격 금지 · {entry_plan.get('label')}"
    )
    if fund_price_adjustment.get('applied'):
        risk_notes.append(
            f"가격 기준: 고수익 paper fund 합의 anchor {entry_plan.get('fund_entry_anchor_price')} / "
            f"target {fund_price_consensus.get('target_median')} / stop {fund_price_consensus.get('stop_median')}을 우선 반영"
        )
    elif fund_price_consensus.get('fund_stop_breached'):
        risk_notes.insert(
            0,
            f"관망 이유: 고수익 paper fund 기준 stop {fund_price_consensus.get('stop_median')}을 현재 기준가 {close}가 이미 이탈해 fund 가격 합의는 무효화 상태",
        )

    recommendation_source_model = 'fund_consensus_primary_committee_reviewed' if fund_consensus_review_candidate else 'strategy_signal_primary_fund_overlay'
    validation_gap_context = {
        'label': '펀드 성향-전략 검증대기' if fund_consensus_review_candidate else '전략 검증대기',
        'source_model': recommendation_source_model,
        'fund_primary_candidate': bool(fund_consensus_review_candidate),
        'meaning': 'fund_consensus_new_or_recent_buy_needs_style_strategy_symbol_validation' if fund_consensus_review_candidate else 'strategy_symbol_validation_needed',
        'sample_requirement': 10,
        'symbol_validation_sample_count': total_symbol_samples,
        'positive_symbol_edge_count': len(positive_symbol_edges),
        'needs_symbol_samples': total_symbol_samples < 10,
        'needs_positive_symbol_edge': len(positive_symbol_edges) <= 0,
        'audit_buy_zone_authority_blocked': bool(audit_authority_block_signals),
        'audit_buy_zone_authority_blockers': sorted({b for s in audit_authority_block_signals for b in ((s.get('audit_buy_zone_authority_gate') or {}).get('blockers') or [])}),
        'fund_styles': sorted((fund_recommendation_consensus or {}).get('fund_styles') or []),
        'buy_fund_count': int((fund_recommendation_consensus or {}).get('buy_fund_count') or 0),
        'policy': 'fund_first_recommendation_authority; strategy_symbol_fields_are_observation_only',
    }
    validation_gap_context['is_validation_needed'] = bool(
        validation_gap_context['needs_symbol_samples']
        or validation_gap_context['needs_positive_symbol_edge']
        or validation_gap_context['audit_buy_zone_authority_blocked']
    )
    market_regime_label = market_regime_label_from(market20, market_context)
    fund_style = fund_style_label(fund_recommendation_consensus, fund_style_consensus)
    strategy_family = strategy_family_label(top_signals)
    symbol_return_20d = symbol_return(rows, 20)
    alpha_score_components = alpha_score_components_for(confidence, symbol_return_20d, market20, fund_style, strategy_family, market_regime_label, top_signals, fund_recommendation_consensus)
    aftermarket_calibration_policy = load_aftermarket_calibration_policy()
    matching_positive_cohorts = [
        c for c in (aftermarket_calibration_policy.get('positive_cohorts') or [])
        if c.get('market') == market_of(symbol) and (c.get('fund_style') in (fund_style, 'unknown') or fund_style == 'unknown')
    ][:3]
    matching_weak_clusters = [
        c for c in (aftermarket_calibration_policy.get('weak_clusters') or [])
        if c.get('market') == market_of(symbol) and (c.get('fund_style') in (fund_style, 'unknown') or fund_style == 'unknown')
    ][:3]
    recovery_overlay = aftermarket_recovery_overlay(market_of(symbol), fund_style, matching_weak_clusters, matching_positive_cohorts)
    if recovery_overlay.get('applied'):
        confidence = max(0, round(float(confidence or 0) - float(recovery_overlay.get('penalty') or 0), 2))
        risk_notes.insert(0, f"성과복구 방어: 최근 20거래일 {fund_style} 코호트 stop-hit 반복으로 점수 -{recovery_overlay.get('penalty')} 적용")
        if action == 'candidate_buy_zone' and recovery_overlay.get('downgrade_to_watch'):
            action = 'watch'
            risk_notes.insert(0, '관망 이유: 최근 완료 추천에서 같은 fund style 손절/시장대비 부진 코호트가 반복되어 복구 모드에서 신규매수 보류')

    fund_strategy_role_context = (fund_recommendation_consensus or {}).get('strategy_role_context') or {}
    preferred_strategy_roles = (fund_recommendation_consensus or {}).get('preferred_strategy_roles') or fund_strategy_role_context.get('preferred_strategy_roles') or []
    fund_eligible_strategy_context = (fund_recommendation_consensus or {}).get('fund_eligible_strategy_context') or {}
    preferred_fund_eligible_strategies = (fund_recommendation_consensus or {}).get('preferred_fund_eligible_strategies') or fund_eligible_strategy_context.get('preferred_fund_eligible_strategies') or []

    validation_gap_context['fund_consensus_evidence'] = fund_consensus_evidence
    validation_gap_context['fund_first_audit_authority'] = fund_first_audit_authority

    validation_basis={
        'top_signal_count': len(top_signals),
        'weighted_strategy_consensus': weighted_consensus,
        'avg_active_excess_return_pct': avg_active_excess,
        'avg_excess_win_rate_pct': avg_excess_win,
        'audit_hard_downgrade': bool(audit_hard_downgrade_signals),
        'audit_hard_downgrade_logics': [s.get('logic') for s in audit_hard_downgrade_signals],
        'audit_buy_zone_authority_blocked': bool(audit_authority_block_signals),
        'audit_buy_zone_authority_blocked_logics': [s.get('logic') for s in audit_authority_block_signals],
        'audit_buy_zone_authority_blockers': sorted({b for s in audit_authority_block_signals for b in ((s.get('audit_buy_zone_authority_gate') or {}).get('blockers') or [])}),
        'raw_audit_buy_zone_authority_blockers': sorted({b for s in raw_audit_authority_block_signals for b in ((s.get('audit_buy_zone_authority_gate') or {}).get('blockers') or [])}),
        'fund_first_audit_authority': fund_first_audit_authority,
        'fund_first_audit_authority_override_applied': bool(fund_first_audit_authority.get('applies')),
        'audit_buy_zone_authority_policy': 'fund-first candidates use D-3Y fund consensus as primary authority; legacy strategy/symbol audit is observation-only while disclosure/financial/fund-stop risks still block',
        'kr_audit_repair_quarantine_signal_count': sum(1 for s in top_signals if (s.get('kr_audit_repair') or {}).get('quarantined_pair') or (s.get('kr_audit_repair') or {}).get('weak_symbol_watch')),
        'kr_audit_repair_promising_signal_count': sum(1 for s in top_signals if (s.get('kr_audit_repair') or {}).get('promising_low_sample')),
        'best_raw_signal_score': best.get('raw_score'),
        'short_horizon_profile': short_horizon_profile,
        'positive_symbol_edge_count': len(positive_symbol_edges),
        'symbol_validation_sample_count': total_symbol_samples,
        'benchmark_20d_return_pct': market20,
        'market_regime_label': market_regime_label,
        'fund_style': fund_style,
        'strategy_family': strategy_family,
        'alpha_score_components': alpha_score_components,
        'aftermarket_calibration_policy': {
            'run_at': aftermarket_calibration_policy.get('run_at'),
            'authority': aftermarket_calibration_policy.get('authority'),
            'matching_positive_cohorts': matching_positive_cohorts,
            'matching_weak_clusters': matching_weak_clusters,
            'recovery_overlay': recovery_overlay,
            'applied_actions': aftermarket_calibration_policy.get('applied_actions') or [],
        },
        'fund_consensus_evidence': fund_consensus_evidence,
        'market_reality': market_reality,
        'market_audit_avg_excess_return_pct': market_reality.get('avg_excess_return_pct') if market_reality else None,
        'market_audit_excess_win_rate_pct': market_reality.get('excess_win_rate_pct') if market_reality else None,
        'market_audit_p10_excess_return_pct': market_reality.get('p10_excess_return_pct') if market_reality else None,
        'market_audit_sample_count': market_reality.get('audited_count') if market_reality else None,
        'symbol_20d_return_pct': symbol_return(rows, 20),
        'symbol_60d_return_pct': symbol_return(rows, 60),
        'disclosure_high': disclosures['high'],
        'disclosure_medium': disclosures['medium'],
        'disclosure_effective_medium': effective_medium,
        'disclosure_medium_softened': disclosures.get('medium_softened'),
        'disclosure_positive': disclosures['positive'],
        'corporate_action_flagged': corporate_action_risk.get('flagged'),
        'corporate_action_severity': corporate_action_risk.get('severity'),
        'financial_score_adjustment': financial_adjustment,
        'valuation_score_adjustment': (financial_quality or {}).get('valuation_score_adjustment'),
        'valuation_policy': (financial_quality or {}).get('valuation_policy'),
        'valuation_metrics': (financial_quality or {}).get('valuation_metrics'),
        'financial_quality_period': (financial_quality or {}).get('latest_period'),
        'financial_warnings': (financial_quality or {}).get('warnings'),
        'financial_supports': (financial_quality or {}).get('supports'),
        'audit_quality_min_score': min([s.get('audit_quality',{}).get('quality_score') for s in top_signals if s.get('audit_quality',{}).get('quality_score') is not None], default=None),
        'audit_quality_flags': sorted({flag for s in top_signals for flag in (s.get('audit_quality',{}).get('quality_flags') or [])}),
        'audit_quality_penalty_total': round(sum(s.get('audit_quality_penalty') or 0 for s in top_signals),2),
        'audit_buy_zone_authority_signal_count': sum(1 for s in top_signals if (s.get('audit_buy_zone_authority_gate') or {}).get('buy_zone_authority', True)),
        'target_adjustment_count': sum(1 for s in top_signals if s.get('target_policy')),
        'target_adjustment_applied_count': sum(1 for s in top_signals if (s.get('target_policy') or {}).get('applied')),
        'target_adjustment_provisional_count': sum(1 for s in top_signals if (s.get('target_policy') or {}).get('acceptance_status') == 'provisional_more_samples_needed'),
        'target_adjustment_rejected_count': sum(1 for s in top_signals if s.get('target_policy') and not (s.get('target_policy') or {}).get('applied') and (s.get('target_policy') or {}).get('acceptance_status') != 'provisional_more_samples_needed'),
        'target_adjustments': [s.get('target_policy') for s in top_signals if s.get('target_policy')],
        'strategy_context_router': {'run_at': strategy_router.get('run_at'), 'regime_context': strategy_router.get('regime_context'), 'top_signal_decisions': [s.get('strategy_context_router') for s in top_signals if s.get('strategy_context_router')]},
        'tail_kill_signal_count': len(tail_kill_signals) if 'tail_kill_signals' in locals() else 0,
        'thin_no_edge_gate': bool(thin_no_edge) if 'thin_no_edge' in locals() else False,
        'high_confidence_historical_strategy_count': high_confidence_count,
        'research_quality_override': research_quality_ok,
        'audit_contract_supportive': audit_contract_supportive,
        'audit_contract_trust_axes': audit_contract_axes,
        'trade_eligible_strategy_count': sum(1 for s in top_signals if (s.get('strategy_success_gate') or {}).get('trade_eligible_strategy')),
        'blocked_historical_edge_count': len([1 for s in signals if (s.get('historical_edge_policy') or {}).get('blocked')]),
        'preferred_historical_edge_count': sum(1 for s in top_signals if (s.get('historical_edge_policy') or {}).get('preferred')),
        'research_only_strategy_count': sum(1 for s in top_signals if (s.get('strategy_success_gate') or {}).get('tier') == 'research_only'),
        'technical_signal_role': 'supporting_alpha_only' if technical_support_signals else 'none',
        'indicator_family_counts': {fam: sum(1 for s in top_signals if s.get('indicator_family') == fam) for fam in sorted({s.get('indicator_family') for s in top_signals if s.get('indicator_family')})},
        'indicator_roles': sorted({s.get('indicator_role') for s in top_signals if s.get('indicator_role')}),
        'technical_risk_context': technical_context,
        'manual_theme_reality_risk': theme_reality_risk,
        'indicator_risk_penalty': indicator_risk_penalty,
        'indicator_guard_flags': indicator_guard_flags,'org_profile':policy.get('profile'),'aggressive_research_signal_count':aggressive_research_count if 'aggressive_research_count' in locals() else 0,
        'atr14_pct': technical_context.get('atr14_pct') if technical_context else None,
        'adx14': technical_context.get('adx14') if technical_context else None,
        'volume_confirmation': technical_context.get('volume_confirmation') if technical_context else None,
        'technical_support_signal_count': len(technical_support_signals),
        'asymmetric_alpha_signal_count': len(asymmetric_alpha_signals),
        'position_size_hint': ('small' if (technical_context or {}).get('position_size_hint_from_indicators') == 'small' else ('small' if asymmetric_alpha_signals else ('avoid_or_tiny' if technical_support_signals else 'normal'))),
        'lookahead_safety': {'entry_timing':'next_bar_after_signal_close','uses_future_data':False,'same_bar_exit_assumed':False,'close_confirmation_required':True},
        'validation_split_note': 'strategy registry separates historical aggregate and latest rolling/forward window metrics',
        'best_logic_hysteresis': hysteresis_note,
        'score_smoothing': score_smoothing_note,
        'raw_confidence_score': raw_confidence,
        'entry_plan': entry_plan,
        'target_buy_price': entry_plan.get('target_buy_price'),
        'acceptable_entry_upper': entry_plan.get('acceptable_entry_upper'),
        'chase_above_price': entry_plan.get('chase_above_price'),
        'first_take_profit_policy': first_take_profit_policy,
        'target_price_source': target_price_source,
        'target_price_source_label': target_price_source_label,
        'fund_price_consensus': fund_price_consensus,
        'fund_price_adjustment': fund_price_adjustment,
        'market_context': market_context,
        'mover_context': mover_context,
        'falling_knife_guard': falling_knife,
        'supply_close_context': supply_context,
        'supply_close_explanation': supply_close_plain_text(supply_context) if supply_context else investor_flow_plain_text(investor_flow_context),
        'supply_close_score_adjustment': combined_supply_adjustment,
        'supply_close_score_adjustment_pct': combined_supply_adjustment.get('adjustment'),
        'supply_close_base_adjustment_pct': supply_score_adjustment.get('adjustment'),
        'investor_flow_seed_adjustment_pct': investor_flow_adjustment.get('adjustment'),
        'investor_flow_seed_context': investor_flow_context,
        'investor_flow_status': ('db_persisted_provisional_seed' if (investor_flow_context or {}).get('db_linked') else ((investor_flow_context or {}).get('coverage_status') or (supply_context or {}).get('investor_flow_status') or 'not_available_in_local_db')),
        'market_context_score_boost': market_context_boost,
        'directional_score_adjustment': directional_score_adjustment,
        'next_trade_issue_context': next_trade_issue_context,
        'next_trade_issue_context_adjustment': issue_context_adjustment,
        'fund_consensus': fund_symbol_consensus,
        'fund_recommendation_consensus': fund_recommendation_consensus,
        'fund_strategy_role_context': fund_strategy_role_context,
        'preferred_strategy_roles': preferred_strategy_roles[:6],
        'fund_eligible_strategy_context': fund_eligible_strategy_context,
        'preferred_fund_eligible_strategies': preferred_fund_eligible_strategies[:8],
        'strategy_role_translation_policy': 'strategy evaluation is retained as fund/style/context observation; it does not restore strategy-first recommendation authority',
        'fund_style_consensus': fund_style_consensus,
        'fund_consensus_score_boost': fund_consensus_boost,
        'fund_recommendation_score_boost': fund_recommendation_boost,
        'fund_recommendation_priority': fund_recommendation_priority_context,
        'committee_fund_universe': committee_fund_universe,
        'committee_support_vector': committee_vector,
        'committee_support_kind': committee_fund_universe.get('committee_support_kind'),
        'committee_universe_score': committee_fund_universe.get('committee_universe_score'),
        'committee_universe_score_boost': committee_universe_boost,
        'committee_strong_support': committee_fund_universe.get('strong_committees') or [],
        'portfolio_overlap_penalty': committee_fund_universe.get('portfolio_overlap_penalty'),
        'portfolio_construction': committee_portfolio,
        'portfolio_construction_penalty': committee_portfolio_penalty,
        'portfolio_diversification_bonus': committee_fund_universe.get('portfolio_diversification_bonus'),
        'fund_allocation_guardrail': fund_recommendation_priority_context.get('allocation_guardrail') or {},
        'fund_consensus_review_candidate': fund_consensus_review_candidate,
        'fund_style_overlay_present': bool(fund_style_consensus),
        'fund_style_overlay_source': 'fund_consensus_summary_plus_symbol_fund_recommendation_styles',
        'fund_style_overlay_top_styles': sorted(
            [{'style': style, 'weight': weight} for style, weight in (fund_style_consensus or {}).items()],
            key=lambda x: float(x.get('weight') or 0),
            reverse=True,
        )[:8],
        'recommendation_source_model': recommendation_source_model,
        'validation_gap_context': validation_gap_context,
        'fund_style_strategy_validation_state': validation_gap_context,
        'fund_style_context_alignment': [s.get('fund_style_context_alignment') for s in top_signals if s.get('fund_style_context_alignment')],
        'fund_style_consensus_boost_total': round(sum(s.get('fund_style_consensus_boost') or 0 for s in top_signals),2),
        'decision_evidence_links': {
            'fund_evidence_used': bool(fund_symbol_consensus or fund_recommendation_consensus or fund_style_consensus),
            'fund_style_overlay_present': bool(fund_style_consensus),
            'fund_style_overlay_boost_total': round(sum(s.get('fund_style_consensus_boost') or 0 for s in top_signals),2),
            'fund_style_top_styles': sorted(
                [{'style': style, 'weight': weight} for style, weight in (fund_style_consensus or {}).items()],
                key=lambda x: float(x.get('weight') or 0),
                reverse=True,
            )[:5],
            'fund_votes': int((fund_symbol_consensus or {}).get('votes') or (fund_symbol_consensus or {}).get('vote_count') or 0),
            'fund_score_boost': fund_consensus_boost,
            'fund_recommendation_buy_fund_count': int((fund_recommendation_consensus or {}).get('buy_fund_count') or 0),
            'fund_recommendation_score_boost': fund_recommendation_boost,
            'fund_recommendation_priority_score': fund_recommendation_priority_context.get('priority_score'),
            'fund_recommendation_risk_capped_fund_count': fund_recommendation_priority_context.get('risk_capped_fund_count') or 0,
            'fund_primary_review_candidate': fund_recommendation_priority_context.get('primary_review_candidate'),
            'supply_evidence_used': bool(supply_context or investor_flow_context),
            'supply_score_boost': combined_supply_adjustment.get('adjustment'),
            'investor_flow_seed_boost': investor_flow_adjustment.get('adjustment'),
            'policy': 'decision_support_only_validation_gated_no_real_orders',
        },
        'strategy_quality_tier': strategy_quality_tier,
        'strategy_quality_tier_penalty': quality_tier_penalty,
        'market_context_impact_score': market_context.get('impact_score') if market_context else None,
        'market_context_tags': market_context.get('source_tags') if market_context else [],
        'mover_context_policy': (mover_context or {}).get('recommendation_link_policy'),
        'falling_knife_quarantine': bool(falling_knife.get('quarantine')),
        'main_surface_eligible': bool(falling_knife.get('main_surface_eligible')),
    }
    validation_basis['promotion_blockers'] = build_promotion_blockers(action, validation_basis, disclosures, financial_adjustment, high_confidence_count, fund_recommendation_consensus)
    validation_basis['promotion_blocker_codes'] = [b.get('code') for b in validation_basis['promotion_blockers']]
    validation_gap_context['promotion_blockers'] = validation_basis['promotion_blockers']
    validation_gap_context['is_validation_needed'] = bool(validation_gap_context.get('is_validation_needed') or validation_basis['promotion_blockers'])
    validation_basis['audit_reliability_contract'] = audit_contract
    validation_basis['audit_reliability_tags'] = audit_contract.get('labels') or []
    validation_basis['regime_fit'] = audit_contract.get('regime_fit') or {}
    validation_basis['fund_fit_reason'] = audit_contract.get('fund_fit_reason')
    grade=confidence_grade(confidence, avg_active_excess, avg_excess_win, total_symbol_samples, len(positive_symbol_edges), disclosures, financial_quality)
    explanation=build_recommendation_reason(symbol, rows, consensus, best, avg_active_excess, avg_excess_win, positive_symbol_edges, market20, disclosures, upside_1_pct, downside_stop_pct, fund_recommendation_consensus, fund_price_adjustment, fund_price_consensus)
    newbie_reason=build_newbie_reason(symbol, action, confidence, fund_recommendation_consensus, positive_symbol_edges, disclosures, upside_1_pct, downside_stop_pct, validation_gap_context)
    human_summary=build_human_decision_summary(symbol, action, confidence, grade, watch_reason, validation_basis, risk_notes)
    human_summary['newbie_reason']=newbie_reason
    human_summary.setdefault('why_now', newbie_reason.get('why_watched_or_recommended'))
    presentation=build_recommendation_presentation(symbol, action, confidence, grade, watch_reason, validation_basis, risk_notes)
    presentation['newbie_reason']=newbie_reason
    best_logic = best['logic']
    # Keep explicit top-level routing/audit metadata for UI and API consumers.
    # The detailed signal list remains available, but these fields prevent
    # clients from having to infer market or primary strategy from nested data.
    recommendation_bucket = 'approved' if action == 'candidate_buy_zone' else ('rejected' if action == 'avoid' else 'watch')
    trade_eligible = action == 'candidate_buy_zone'
    return {
        'symbol':symbol,'market':market_of(symbol),'name':display_name(symbol),'action':action,'action_label':action_label(action),'recommendation_bucket':recommendation_bucket,'bucket':recommendation_bucket,'trade_eligible':trade_eligible,'score':confidence,'last_price':close,'latest_price_date':latest_price_date,'analysis_price':close,'analysis_price_date':latest_price_date,'analysis_price_meta':analysis_meta,'reference_session':analysis_meta.get('reference_session'),'regular_close':analysis_rows[-1]['regular_close'] if 'regular_close' in analysis_rows[-1].keys() else None,'after_hours_close':analysis_rows[-1]['after_hours_close'] if 'after_hours_close' in analysis_rows[-1].keys() else None,
        'target_1':target_1,'target_2':target_2,'target_3':target_3,
        'target_buy_price':entry_plan.get('target_buy_price'),'acceptable_entry_upper':entry_plan.get('acceptable_entry_upper'),'chase_above_price':entry_plan.get('chase_above_price'),'entry_plan':entry_plan,
        'original_target_1':original_target_1,'original_target_2':original_target_2,'original_target_3':original_target_3,
        'stop_reference':tight_stop,'horizon_days':HORIZON_DAYS,'expected_period':'향후 20거래일 기준',
        'short_target_policy':short_target_policy,'target_return_adjustment':target_return_adjustment,'first_take_profit_policy':first_take_profit_policy,'fund_price_consensus':fund_price_consensus,'fund_price_adjustment':fund_price_adjustment,'target_price_source':target_price_source,'target_price_source_label':target_price_source_label,'recommendation_source_model':recommendation_source_model,
        'fund_consensus':fund_symbol_consensus,'fund_recommendation_consensus':fund_recommendation_consensus,'fund_recommendation_priority':fund_recommendation_priority_context,
        'committee_fund_universe':committee_fund_universe,'committee_support_vector':committee_vector,'committee_support_kind':committee_fund_universe.get('committee_support_kind'),'committee_universe_score':committee_fund_universe.get('committee_universe_score'),'committee_strong_support':committee_fund_universe.get('strong_committees') or [],
        'upside_1_pct':upside_1_pct,'upside_2_pct':upside_2_pct,'upside_3_pct':upside_3_pct,
        'original_upside_1_pct':original_upside_1_pct,'original_upside_2_pct':original_upside_2_pct,'original_upside_3_pct':original_upside_3_pct,
        'downside_stop_pct':downside_stop_pct,
        'strategy_consensus':consensus,'weighted_strategy_consensus':weighted_consensus,
        'logic':best_logic,'strategy_id':best_logic,'source_strategy_id':best_logic,'best_logic':best_logic,'best_logic_label':logic_label(best_logic),'best_logic_hysteresis':hysteresis_note,'market_20d_return_pct':market20,'market_regime_label':market_regime_label,'fund_style':fund_style,'strategy_family':strategy_family,'alpha_score_components':alpha_score_components,
        'disclosure_risk':disclosures,'corporate_action_risk':corporate_action_risk,'financial_quality':financial_quality,'financial_score_adjustment':financial_adjustment,'valuation_score_adjustment':(financial_quality or {}).get('valuation_score_adjustment'),'valuation_metrics':(financial_quality or {}).get('valuation_metrics'),'watch_reason':watch_reason,'signals':top_signals,'reasons':reasons,'recommendation_reason':explanation,'human_summary':human_summary,'presentation':presentation,'validation_basis':validation_basis,'confidence_grade':grade,'risk_notes':risk_notes,'short_horizon_profile':short_horizon_profile,
        'audit_reliability_contract':audit_contract,'audit_reliability_tags':audit_contract.get('labels') or [],'regime_fit':audit_contract.get('regime_fit') or {},'fund_fit_reason':audit_contract.get('fund_fit_reason'),'preferred_strategy_roles':preferred_strategy_roles[:6],'fund_strategy_role_context':fund_strategy_role_context,'preferred_fund_eligible_strategies':preferred_fund_eligible_strategies[:8],'fund_eligible_strategy_context':fund_eligible_strategy_context,'validation_gap_context':validation_gap_context,'fund_style_strategy_validation_state':validation_gap_context,
        'technical_signal_role':validation_basis.get('technical_signal_role'),'indicator_family_counts':validation_basis.get('indicator_family_counts'),'indicator_roles':validation_basis.get('indicator_roles'),'technical_support_signal_count':validation_basis.get('technical_support_signal_count'),'asymmetric_alpha_signal_count':validation_basis.get('asymmetric_alpha_signal_count'),'position_size_hint':validation_basis.get('position_size_hint'),'lookahead_safety':validation_basis.get('lookahead_safety'),'market_context':validation_basis.get('market_context'),'kis_market_context':kis_context,'mover_context':validation_basis.get('mover_context'),'falling_knife_guard':validation_basis.get('falling_knife_guard'),'technical_risk_context':validation_basis.get('technical_risk_context'),'indicator_risk_penalty':validation_basis.get('indicator_risk_penalty'),'indicator_guard_flags':validation_basis.get('indicator_guard_flags'),
        'caveat':'검증용'
    }



def market_of(symbol: str) -> str:
    return 'KR' if symbol.endswith(('.KS', '.KQ')) else 'US'


def recommendation_rank_key(item: dict) -> tuple:
    bucket = 2 if item.get('action') == 'candidate_buy_zone' or item.get('recommendation_bucket') == 'approved' or item.get('trade_eligible') else 1
    vb = item.get('validation_basis') or {}
    fund_priority = vb.get('fund_recommendation_priority') or {}
    primary_fund = 1 if fund_priority.get('primary_review_candidate') else 0
    committee_score = float(vb.get('committee_universe_score') or item.get('committee_universe_score') or 0)
    committee_breadth = len(vb.get('committee_strong_support') or item.get('committee_strong_support') or [])
    fund_score = float(fund_priority.get('priority_score') or 0)
    fund_rank_score = 0 if not primary_fund else max(0, 1000 - int(fund_priority.get('rank') or 999)) / 1000
    return (bucket, primary_fund, committee_breadth, committee_score, fund_score, fund_rank_score, float(item.get('score') or 0), float(item.get('weighted_strategy_consensus') or item.get('strategy_consensus') or 0))


def main_surface_exclusion_reasons(item: dict) -> list[str]:
    reasons=[]
    vb=item.get('validation_basis') or {}
    falling=item.get('falling_knife_guard') or vb.get('falling_knife_guard') or {}
    if item.get('action') == 'avoid' or item.get('recommendation_bucket') == 'rejected':
        reasons.append('rejected_or_avoid')
    if item.get('recommendation_bucket') == 'research_watch':
        reasons.append('research_watch_only')
    if float(item.get('score') or 0) <= 0:
        reasons.append('non_positive_score')
    if falling.get('quarantine') or vb.get('main_surface_eligible') is False:
        reasons.append('falling_knife_quarantine')
    return sorted(set(reasons))


def split_main_and_research_watch(items: list[dict]) -> tuple[list[dict], list[dict]]:
    main=[]
    research=[]
    for item in items:
        reasons=main_surface_exclusion_reasons(item)
        item['surface_exclusion_reasons']=reasons
        item['surface']='research_watch' if reasons else 'main_recommendations'
        if reasons:
            item['recommendation_bucket']='research_watch'
            item['bucket']='research_watch'
            item['trade_eligible']=False
            item['visibility_authority']='none'
        (research if reasons else main).append(item)
    return main, research


def recommendation_surface_state(selected: list[dict], fund_seed_symbols: list[str]) -> dict:
    if selected:
        return {'contract_status':'ok','state':'published','reason':None}
    if not fund_seed_symbols:
        return {'contract_status':'ok','state':'abstained','reason':'no_authoritative_fund_seed'}
    return {'contract_status':'ok','state':'abstained','reason':'all_fund_candidates_blocked_by_downstream_gates'}


def latest_selected_recommendations(conn: sqlite3.Connection, runs: int = 2) -> dict:
    """Return symbols selected in the latest N persisted recommendation runs.

    Selection hysteresis uses this short history so a symbol must fall out of
    the cutoff for more than one scheduled run before being removed, as long as
    it remains a current candidate and is still near the cutoff.
    """
    try:
        ensure_recommendation_history(conn)
        run_rows=conn.execute('SELECT DISTINCT run_at FROM recommendation_history ORDER BY run_at DESC LIMIT ?', (runs,)).fetchall()
        run_ats=[r['run_at'] for r in run_rows]
        if not run_ats:
            return {}
        placeholders=','.join('?' for _ in run_ats)
        out={}
        rows=conn.execute(f"""SELECT symbol, market, action, score, strategy_id, run_at, payload_json
                              FROM recommendation_history WHERE run_at IN ({placeholders})
                              ORDER BY run_at DESC""", run_ats).fetchall()
        for r in rows:
            payload={}
            payload=decode_recommendation_payload(r['payload_json'])
            sym=r['symbol']
            item=out.setdefault(sym, {'symbol':sym,'market':r['market'],'action':r['action'],'score':r['score'],'strategy_id':r['strategy_id'],'run_at':r['run_at'],'payload':payload,'recent_selected_runs':[]})
            item['recent_selected_runs'].append(r['run_at'])
            # Keep the most recent row fields for action/score/strategy context.
            if r['run_at'] >= item.get('run_at',''):
                item.update({'market':r['market'],'action':r['action'],'score':r['score'],'strategy_id':r['strategy_id'],'run_at':r['run_at'],'payload':payload})
        for item in out.values():
            item['recent_selected_count']=len(set(item.get('recent_selected_runs') or []))
            item['history_window_runs']=run_ats
        return out
    except Exception:
        return {}


def apply_selection_hysteresis(selected: list[dict], candidates: list[dict], previous: dict, limit: int, margin_points: float = 3.5) -> list[dict]:
    """Keep prior selected symbols near the cutoff to reduce 15-minute list churn.

    A previous symbol can replace a newly-entered symbol only when it is still a
    current candidate, has the same action bucket, and is within margin_points
    of the weakest selected candidate in that market. The previous set covers
    the latest two runs, so a near-cutoff symbol needs more than one miss before
    being removed. This preserves count and does not resurrect symbols that lost
    their current signal.
    """
    if not previous or not selected:
        return selected
    by_symbol={x.get('symbol'): x for x in candidates if x.get('symbol')}
    selected_by_symbol={x.get('symbol'): x for x in selected if x.get('symbol')}
    selected_symbols=set(selected_by_symbol)
    prev_symbols=set(previous)
    changed=[]
    for prev_sym in [s for s in prev_symbols if s not in selected_symbols and s in by_symbol]:
        cand=by_symbol[prev_sym]
        same_market=[x for x in selected if market_of(x.get('symbol','')) == market_of(prev_sym)]
        if len(same_market) < limit:
            continue
        replacement_pool=[x for x in same_market if x.get('symbol') not in prev_symbols]
        if not replacement_pool:
            continue
        weakest=min(replacement_pool, key=recommendation_rank_key)
        if cand.get('action') != weakest.get('action'):
            continue
        score_gap=round(float(weakest.get('score') or 0) - float(cand.get('score') or 0), 2)
        if score_gap <= margin_points:
            selected=[cand if x is weakest else x for x in selected]
            selected_symbols.discard(weakest.get('symbol'))
            selected_symbols.add(prev_sym)
            prev_info=previous.get(prev_sym) or {}
            cand.setdefault('selection_hysteresis', {'kept_from_recent_history': True, 'replaced_symbol': weakest.get('symbol'), 'score_gap_vs_replaced': score_gap, 'margin_points': margin_points, 'recent_selected_count': prev_info.get('recent_selected_count'), 'recent_selected_runs': prev_info.get('recent_selected_runs', [])[:3]})
            changed.append(cand['selection_hysteresis'])
    return sorted(selected, key=recommendation_rank_key, reverse=True)


def top_by_market(recs: list[dict], per_market_limit: int, previous: dict | None = None) -> list[dict]:
    buckets = {'KR': [], 'US': []}
    for rec in recs:
        buckets.setdefault(market_of(rec['symbol']), []).append(rec)
    for rows in buckets.values():
        rows.sort(key=recommendation_rank_key, reverse=True)
    merged = []
    for market in ('KR', 'US'):
        market_selected=buckets.get(market, [])[:per_market_limit]
        if previous:
            market_selected=apply_selection_hysteresis(market_selected, buckets.get(market, []), previous, per_market_limit)
        merged.extend(market_selected)
    return sorted(merged, key=recommendation_rank_key, reverse=True)


def ensure_recommendation_history(conn: sqlite3.Connection) -> None:
    conn.execute('''
        CREATE TABLE IF NOT EXISTS recommendation_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_at TEXT NOT NULL,
            symbol TEXT NOT NULL,
            market TEXT,
            action TEXT NOT NULL,
            score REAL,
            strategy_id TEXT,
            target_1 REAL,
            stop_reference REAL,
            confidence_grade TEXT,
            payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(run_at, symbol)
        )
    ''')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_recommendation_history_run_at ON recommendation_history(run_at)')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_recommendation_history_symbol_run ON recommendation_history(symbol, run_at)')


def recommendation_snapshot_row(run_at: str, item: dict) -> tuple:
    grade=item.get('confidence_grade') or {}
    grade_level=grade.get('level') if isinstance(grade, dict) else None
    return (
        run_at,
        item.get('symbol'),
        item.get('market') or market_of(item.get('symbol','')),
        item.get('action') or 'watch',
        item.get('score'),
        item.get('strategy_id') or item.get('source_strategy_id') or item.get('logic') or item.get('best_logic'),
        item.get('target_1'),
        item.get('stop_reference'),
        grade_level,
        encode_recommendation_payload(item),
        datetime.now(timezone.utc).isoformat(),
    )


def save_recommendation_history(run_at: str, selected: list[dict]) -> dict:
    # This agent can run twice in the pipeline (before/after disclosure refresh) while
    # other diagnostics read the same SQLite DB. Use a bounded retry around the small
    # history write so transient cron overlap does not fail the whole paper pipeline.
    last_exc=None
    previous={}
    current={item.get('symbol'): item for item in selected if item.get('symbol')}
    for attempt in range(4):
        conn=sqlite3.connect(get_settings().database_path, timeout=45); conn.row_factory=sqlite3.Row
        try:
            conn.execute('PRAGMA busy_timeout=60000')
            ensure_recommendation_history(conn)
            prev_row=conn.execute('SELECT MAX(run_at) AS run_at FROM recommendation_history WHERE run_at < ?', (run_at,)).fetchone()
            prev_run=prev_row['run_at'] if prev_row and prev_row['run_at'] else None
            previous={}
            if prev_run:
                for row in conn.execute('SELECT symbol, action, score, strategy_id, payload_json FROM recommendation_history WHERE run_at=?', (prev_run,)).fetchall():
                    prev_item=dict(row)
                    prev_payload = decode_recommendation_payload(row['payload_json'])
                    prev_item['recommendation_bucket']=prev_payload.get('recommendation_bucket') or prev_payload.get('bucket')
                    previous[row['symbol']]=prev_item
            conn.executemany('''
                INSERT OR REPLACE INTO recommendation_history
                (run_at, symbol, market, action, score, strategy_id, target_1, stop_reference, confidence_grade, payload_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', [recommendation_snapshot_row(run_at, item) for item in selected if item.get('symbol')])
            storage_stats = recommendation_payload_storage_stats(next(iter(current.values()), {})) if current else {}
            if storage_stats:
                print(f"recommendation_history_payload_storage compressed={storage_stats.get('compressed')} ratio={storage_stats.get('compression_ratio')} raw_bytes={storage_stats.get('raw_bytes')} stored_bytes={storage_stats.get('stored_bytes')}")
            conn.commit(); conn.close(); break
        except sqlite3.OperationalError as exc:
            last_exc=exc
            try: conn.rollback(); conn.close()
            except Exception: pass
            if 'locked' not in str(exc).lower() or attempt >= 3:
                raise
            time.sleep(2 * (attempt + 1))
    else:
        raise last_exc

    new_symbols=sorted([s for s in current if s not in previous])
    removed_symbols=sorted([s for s in previous if s not in current])
    action_changes=[]; score_changes=[]; strategy_changes=[]; bucket_changes=[]
    for sym,item in current.items():
        old=previous.get(sym)
        if not old: continue
        old_action=old.get('action'); new_action=item.get('action')
        if old_action != new_action:
            action_changes.append({'symbol':sym,'old_action':old_action,'new_action':new_action})
        old_score=old.get('score')
        new_score=item.get('score')
        if old_score is not None and new_score is not None:
            delta=round(float(new_score)-float(old_score),2)
            if abs(delta) >= 5:
                score_changes.append({'symbol':sym,'old_score':round(float(old_score),2),'new_score':round(float(new_score),2),'delta':delta})
        old_bucket=old.get('recommendation_bucket')
        new_bucket=item.get('recommendation_bucket') or item.get('bucket')
        if old_bucket != new_bucket:
            bucket_changes.append({'symbol':sym,'old_bucket':old_bucket,'new_bucket':new_bucket})
        old_strategy=old.get('strategy_id')
        new_strategy=item.get('strategy_id') or item.get('source_strategy_id') or item.get('logic') or item.get('best_logic')
        if old_strategy and new_strategy and old_strategy != new_strategy:
            strategy_changes.append({'symbol':sym,'old_strategy_id':old_strategy,'new_strategy_id':new_strategy})
    score_changes=sorted(score_changes,key=lambda x:abs(x['delta']),reverse=True)
    return {
        'previous_run_at': prev_run,
        'new_symbols': new_symbols,
        'removed_symbols': removed_symbols,
        'action_changes': action_changes,
        'score_changes': score_changes[:10],
        'strategy_changes': strategy_changes[:10],
        'bucket_changes': bucket_changes[:20],
        'change_count': len(new_symbols)+len(removed_symbols)+len(action_changes)+len(score_changes)+len(strategy_changes)+len(bucket_changes),
    }




def strip_stale_watch_critic_warning(items: list[dict]) -> None:
    for item in items or []:
        watch = item.get('watch_reason')
        if isinstance(watch, dict):
            watch.pop('critic_warning', None)


def export_recommendations_status(packet: dict) -> None:
    items = packet.get('items') or []
    changed = packet.get('recommendation_changes') or {}
    status_packet = {
        'run_at': packet.get('run_at'),
        'status': packet.get('status') or ((packet.get('contract') or {}).get('status')) or 'ok',
        'item_count': len(items),
        'market_counts': packet.get('market_counts'),
        'active_strategy_count': packet.get('active_strategy_count'),
        'effective_strategy_count': packet.get('effective_strategy_count'),
        'repair_active_strategy_count': packet.get('repair_active_strategy_count'),
        'fund_recommendation_seed_count': packet.get('fund_recommendation_seed_count'),
        'fund_consensus_seed_count': packet.get('fund_consensus_seed_count'),
        'fund_seed_source': packet.get('fund_seed_source'),
        'fund_recommendation_seed_selected_count': packet.get('fund_recommendation_seed_selected_count'),
        'candidate_market_counts': packet.get('candidate_market_counts'),
        'bucket_counts': {k: sum(1 for r in items if r.get('recommendation_bucket') == k) for k in ('approved', 'watch', 'research_watch', 'rejected')},
        'change_summary': {
            'change_count': changed.get('change_count'),
            'new_symbols': changed.get('new_symbols') or [],
            'removed_symbols': changed.get('removed_symbols') or [],
            'action_changes': compact_value(changed.get('action_changes') or [], list_limit=5, depth=2),
            'bucket_changes': compact_value(changed.get('bucket_changes') or changed.get('post_committee_bucket_changes') or [], list_limit=8, depth=2),
        },
        'quality_notes': compact_value(packet.get('aggregate_quality_notes') or [], list_limit=5, depth=2),
        'top_items': [compact_recommendation_item(item) for item in items[:20]],
        'artifact_refs': {'full': {'path': '/tmp/recommendations_latest.json', 'purpose': 'full recommendation cards; prefer compact API/status first'}},
    }
    for out in (Path('/tmp/recommendations_status_latest.json'), ROOT / 'static' / 'recommendations_status_latest.json'):
        out.write_text(json.dumps(status_packet, ensure_ascii=False, indent=2), encoding='utf-8')

def export_recommendation_history_static(latest_changes: dict | None = None, runs: int = 50) -> None:
    conn=sqlite3.connect(get_settings().database_path, timeout=30); conn.row_factory=sqlite3.Row
    ensure_recommendation_history(conn)
    run_rows=conn.execute('SELECT DISTINCT run_at FROM recommendation_history ORDER BY run_at DESC LIMIT ?', (runs,)).fetchall()
    run_ats=[r['run_at'] for r in run_rows]
    items=[]
    if run_ats:
        placeholders=','.join('?' for _ in run_ats)
        rows=conn.execute(f'''SELECT run_at, symbol, market, action, score, strategy_id, target_1, stop_reference, confidence_grade, payload_json
                              FROM recommendation_history WHERE run_at IN ({placeholders})
                              ORDER BY run_at DESC, market ASC, score DESC''', run_ats).fetchall()
        latest_prices={}
        symbols=sorted({r['symbol'] for r in rows})
        if symbols:
            sym_placeholders=','.join('?' for _ in symbols)
            for pr in conn.execute(f'''SELECT symbol, date, close AS regular_close, after_hours_close, COALESCE(reference_close, after_hours_close, close) AS close, COALESCE(reference_session, CASE WHEN after_hours_close IS NOT NULL THEN 'post_market' ELSE 'regular' END) AS reference_session FROM price_bars
                                      WHERE symbol IN ({sym_placeholders}) AND timeframe='1d'
                                      ORDER BY symbol, date DESC''', symbols).fetchall():
                latest_prices.setdefault(pr['symbol'], {'latest_price_date': pr['date'], 'latest_close': pr['close'], 'regular_close': pr['regular_close'], 'after_hours_close': pr['after_hours_close'], 'reference_session': pr['reference_session']})
        for r in rows:
            payload=decode_recommendation_payload(r['payload_json'])
            price=latest_prices.get(r['symbol'], {})
            items.append({'run_at':r['run_at'],'symbol':r['symbol'],'name':payload.get('name'),'market':r['market'],'action':r['action'],'score':r['score'],'strategy_id':r['strategy_id'],'latest_price_date':price.get('latest_price_date'),'latest_close':price.get('latest_close'),'regular_close':price.get('regular_close'),'after_hours_close':price.get('after_hours_close'),'reference_session':price.get('reference_session'),'target_1':r['target_1'],'stop_reference':r['stop_reference'],'confidence_grade':r['confidence_grade'],'action_label':payload.get('action_label'),'recommendation_reason':payload.get('recommendation_reason'),'risk_notes':payload.get('risk_notes') or []})
    conn.close()
    by_symbol={}
    for item in items:
        sym=item['symbol']
        stats=by_symbol.setdefault(sym,{'symbol':sym,'name':item.get('name'),'market':item.get('market'),'count':0,'latest_score':None,'latest_action':None,'latest_run_at':None,'first_run_at':item.get('run_at'),'last_strategy_id':None})
        stats['count'] += 1
        stats['first_run_at'] = item.get('run_at')
        if stats['latest_run_at'] is None or item.get('run_at') > stats['latest_run_at']:
            stats['latest_run_at']=item.get('run_at'); stats['latest_score']=item.get('score'); stats['latest_action']=item.get('action'); stats['last_strategy_id']=item.get('strategy_id')
    packet={'runs':run_ats,'items':items,'by_symbol':sorted(by_symbol.values(), key=lambda x:(x.get('latest_run_at') or '', x.get('latest_score') or 0), reverse=True),'latest_changes':latest_changes,'summary':{'run_count':len(run_ats),'item_count':len(items),'symbol_count':len(by_symbol)}}
    out=ROOT / 'static' / 'recommendation_history.json'
    out.write_text(json.dumps(packet, ensure_ascii=False, indent=2), encoding='utf-8')


def fund_consensus_evidence_summary(fund_recommendation_consensus: dict | None) -> dict:
    fund = fund_recommendation_consensus or {}
    support = fund.get('support_age_quality') or {}
    buy_funds = int(fund.get('buy_fund_count') or 0)
    supporting = int(fund.get('supporting_fund_count') or len(fund.get('participating_funds') or []) or buy_funds)
    admitted = bool(support.get('all_support_admitted')) and int(support.get('non_admitted_support_count') or 0) == 0
    positive_funds = int(support.get('positive_fund_count') or 0)
    high_quality = int(support.get('high_quality_fund_count') or 0)
    effective_days = int(support.get('min_effective_evidence_days') or 0)
    min_age = int(support.get('min_age_days') or 0)
    breadth = float(fund.get('support_breadth_score') or 0)
    support_type = fund.get('support_type') or 'unknown'
    strong = bool(admitted and effective_days >= 1096 and buy_funds >= 2 and positive_funds >= 2 and (high_quality >= 1 or breadth >= 35))
    conditional = bool(admitted and effective_days >= 1096 and buy_funds >= 1 and positive_funds >= 1)
    return {
        'policy': 'fixed_d3y_fund_consensus_counts_as_primary_evidence_for_fund_first_candidates',
        'strong': strong,
        'conditional': conditional,
        'admitted_support': admitted,
        'buy_fund_count': buy_funds,
        'supporting_fund_count': supporting,
        'positive_fund_count': positive_funds,
        'high_quality_fund_count': high_quality,
        'support_breadth_score': round(breadth, 2),
        'support_type': support_type,
        'min_effective_evidence_days': effective_days,
        'min_age_days': min_age,
        'interpretation': 'fund evidence can downgrade missing per-symbol validation from hard block to conditional validation task; it never overrides tail/disclosure/admission hard risk',
    }


def fund_first_audit_authority_profile(fund_evidence: dict, audit_signals: list[dict], disclosures: dict, effective_medium: int, financial_adjustment: float, fund_price_consensus: dict | None, tail_kill_signals: list[dict] | None = None) -> dict:
    raw_blockers = sorted({b for s in audit_signals for b in ((s.get('audit_buy_zone_authority_gate') or {}).get('blockers') or [])})
    overridable = {'negative_expected_excess_value', 'no_authorized_audit_context'}
    hard_blockers = sorted(set(raw_blockers) - overridable)
    stop_breached = bool((fund_price_consensus or {}).get('fund_stop_breached'))
    hard_risk = bool((disclosures.get('high') or 0) > 0 or effective_medium >= 2 or financial_adjustment <= -15 or stop_breached or tail_kill_signals)
    applies = bool(fund_evidence.get('strong') and raw_blockers and not hard_blockers and not hard_risk)
    return {
        'policy': 'fund_first_buy_zone_authority_v1_d3y_consensus_can_override_strategy_audit_ev_context_gap_only',
        'applies': applies,
        'fund_evidence_strong': bool(fund_evidence.get('strong')),
        'raw_blockers': raw_blockers,
        'overridable_blockers': sorted(set(raw_blockers).intersection(overridable)),
        'hard_blockers': hard_blockers,
        'hard_risk': hard_risk,
        'stop_breached': stop_breached,
        'interpretation': 'D-3Y admitted fund consensus is primary recommendation evidence; strategy/symbol audit is observation-only and never overrides disclosure, financial, or fund stop risk.',
    }


def build_promotion_blockers(action: str, validation_basis: dict, disclosures: dict, financial_adjustment: float, high_confidence_count: int, fund_recommendation_consensus: dict) -> list[dict]:
    blockers=[]
    fund_evidence = validation_basis.get('fund_consensus_evidence') or fund_consensus_evidence_summary(fund_recommendation_consensus)
    fund_primary = validation_basis.get('recommendation_source_model') == 'fund_consensus_primary_committee_reviewed' or bool(fund_recommendation_consensus)
    fund_can_carry_symbol_gap = bool(fund_primary and fund_evidence.get('conditional'))
    def add(code, label, detail=None, severity='block'):
        if any(b.get('code') == code for b in blockers):
            return
        blockers.append({'code': code, 'label': label, 'detail': detail, 'severity': severity})
    if action != 'candidate_buy_zone':
        add('not_buy_zone_action', '현재 추천 액션이 buy-zone 아님', f"action={action}", 'info')
    if validation_basis.get('audit_buy_zone_authority_blocked'):
        add('audit_buy_zone_authority_blocked', 'buy-zone authority gate 차단', ', '.join(validation_basis.get('audit_buy_zone_authority_blockers') or []) or None)
    elif validation_basis.get('fund_first_audit_authority_override_applied'):
        raw = ', '.join(validation_basis.get('raw_audit_buy_zone_authority_blockers') or []) or None
        add('fund_first_audit_authority_override', 'D-3Y fund consensus가 strategy audit gap을 보완', raw, 'watch')
    if int(validation_basis.get('symbol_validation_sample_count') or 0) < 10:
        sev = 'watch' if fund_can_carry_symbol_gap else 'block'
        label = 'fund consensus 후보: 전략/종목 관측치는 사후 학습용' if fund_can_carry_symbol_gap else 'fund/style/context outcome 관측 부족'
        add('validation_sample_shortage', label, f"samples={validation_basis.get('symbol_validation_sample_count') or 0}/10; fund_evidence={fund_evidence.get('support_type')}:{fund_evidence.get('buy_fund_count')} funds", sev)
    if int(validation_basis.get('positive_symbol_edge_count') or 0) <= 0:
        sev = 'watch' if fund_can_carry_symbol_gap else 'block'
        label = 'fund consensus 후보: positive symbol edge는 후속 검증' if fund_can_carry_symbol_gap else 'positive symbol edge 부족'
        add('no_positive_symbol_edge', label, f"positive_edges={validation_basis.get('positive_symbol_edge_count') or 0}; fund_evidence={fund_evidence.get('support_type')}:{fund_evidence.get('buy_fund_count')} funds", sev)
    if validation_basis.get('audit_hard_downgrade'):
        add('audit_hard_downgrade', '감사 품질 hard downgrade', ', '.join(validation_basis.get('audit_hard_downgrade_logics') or []) or None)
    if validation_basis.get('thin_no_edge_gate'):
        add('thin_no_edge_gate', 'thin/no-edge profit guard 차단')
    if int(validation_basis.get('tail_kill_signal_count') or 0) > 0:
        add('tail_risk_guard', 'left-tail risk guard 차단', f"signals={validation_basis.get('tail_kill_signal_count')}")
    if high_confidence_count <= 0:
        add('no_high_confidence_history', '고신뢰 과거이력검증 전략 부족', None, 'watch')
    if financial_adjustment <= -15:
        add('financial_quality_gate', '재무/밸류에이션 gate 차단', f"adjustment={financial_adjustment}")
    if (disclosures.get('high') or 0) > 0 or int(disclosures.get('effective_medium', disclosures.get('medium', 0)) or 0) >= 2:
        add('disclosure_risk_gate', '공시 리스크 gate 차단', f"high={disclosures.get('high') or 0}, effective_medium={disclosures.get('effective_medium', disclosures.get('medium', 0)) or 0}")
    support= (fund_recommendation_consensus or {}).get('support_age_quality') or {}
    if support.get('all_support_admitted') is False or int(support.get('non_admitted_support_count') or 0) > 0:
        add('fund_admission_incomplete', '일부 fund D-3Y admission 미완료', f"non_admitted={support.get('non_admitted_support_count')}")
    return blockers

def force_watch_only(item: dict, note: str, bucket_label: str, policy: str, extra_gap: dict | None = None) -> None:
    item['action'] = 'watch'
    item['action_label'] = '검증대기'
    item['recommendation_bucket'] = 'research_watch'
    item['recommendation_bucket_label'] = bucket_label
    item['bucket'] = 'research_watch'
    item['trade_eligible'] = False
    notes = list(item.get('risk_notes') or [])
    if note not in notes:
        notes.insert(0, note)
    item['risk_notes'] = notes
    vb = item.get('validation_basis') or {}
    gap = vb.get('validation_gap_context') or item.get('validation_gap_context') or {}
    gap['is_validation_needed'] = True
    gap['policy'] = policy
    if extra_gap:
        gap.update(extra_gap)
    vb['validation_gap_context'] = gap
    item['validation_basis'] = vb
    item['validation_gap_context'] = gap

def enforce_audit_repair_watch_only(items: list[dict], repair_strategy_mode: bool) -> None:
    for item in items:
        vb = item.get('validation_basis') or {}
        fund_evidence = vb.get('fund_consensus_evidence') or {}
        fund_first_repair_override = bool(repair_strategy_mode and fund_evidence.get('strong'))
        audit_blocked = bool(vb.get('audit_buy_zone_authority_blocked'))
        if not ((repair_strategy_mode and not fund_first_repair_override) or audit_blocked):
            if fund_first_repair_override:
                vb['repair_watch_strategy_mode_fund_override'] = True
                vb['repair_watch_strategy_mode_policy'] = 'strong D-3Y fund consensus is primary authority; inactive strategy registry is a validation/sizing caution, not a fund-first blocker'
                item['validation_basis'] = vb
            continue
        blockers = list(vb.get('audit_buy_zone_authority_blockers') or [])
        if repair_strategy_mode and not fund_first_repair_override:
            vb['audit_buy_zone_authority_blocked'] = True
            if 'repair_watch_strategy_mode' not in blockers:
                blockers.append('repair_watch_strategy_mode')
            vb['audit_buy_zone_authority_policy'] = 'fund-first recommendation mode: no active strategy registry is required; strategy/symbol fields are observation-only'
            vb['audit_buy_zone_authority_blockers'] = sorted(set(blockers))
            item['validation_basis'] = vb
        if item.get('action') != 'candidate_buy_zone' and not item.get('trade_eligible'):
            continue
        force_watch_only(
            item,
            'repair-watch/audit gate: negative EV, left-tail, period instability, or inactive strategy context blocks buy-zone/trade authority',
            'audit/repair 검증대기',
            'audit_or_repair_watch_blocks_buy_zone_authority_until_positive_ev_tail_period_evidence',
            {'audit_buy_zone_authority_blocked': True, 'audit_buy_zone_authority_blockers': sorted(set(blockers))},
        )

def enforce_fund_admission_watch_only(items: list[dict]) -> None:
    for item in items:
        vb=item.get('validation_basis') or {}
        frc=vb.get('fund_recommendation_consensus') or item.get('fund_recommendation_consensus') or {}
        support=frc.get('support_age_quality') or {}
        try:
            max_age_weight=float(support.get('max_age_weight') if support.get('max_age_weight') is not None else 1.0)
        except Exception:
            max_age_weight=1.0
        details=frc.get('fund_details') or []
        admission_limited=frc.get('fund_seed_authority') == 'watch_only_zero_authority'
        admission_limited = admission_limited or max_age_weight < 1.0 or any((d.get('age_weight') is not None and float(d.get('age_weight') or 0) < 1.0) for d in details)
        admission_limited = admission_limited or bool(support.get('all_support_admitted') is False or int(support.get('non_admitted_support_count') or 0) > 0)
        admission_limited = admission_limited or any(d.get('admission_eligible') is False or d.get('admission_status') in ('young_d3y_evidence','no_admission_evidence','missing_admission_replay','stale_admission_replay') for d in details)
        fund_primary=bool(vb.get('fund_consensus_review_candidate') or frc)
        if not (fund_primary and admission_limited):
            continue
        item['action']='watch'
        item['action_label']='검증대기'
        item['recommendation_bucket']='research_watch'
        item['recommendation_bucket_label']='펀드 D-3Y 검증대기'
        item['trade_eligible']=False
        notes=list(item.get('risk_notes') or [])
        note='D-3Y admission 미통과 fund seed는 watch-only 추천 근거로만 표시; buy/trade 승인은 차단'
        if note not in notes:
            notes.insert(0,note)
        item['risk_notes']=notes
        gap=vb.get('validation_gap_context') or {}
        gap['is_validation_needed']=True
        gap['needs_fixed_d3y_admission']=True
        gap['policy']='young_d3y_fund_seed_display_only_buy_trade_blocked'
        gap['admission_statuses']=sorted({str(d.get('admission_status')) for d in details if d.get('admission_status')})
        vb['validation_gap_context']=gap
        item['validation_basis']=vb



def _scout_float(value):
    try:
        return float(value)
    except Exception:
        return None


def build_momentum_scout(conn: sqlite3.Connection, enabled_markets: set[str] | None = None, limit: int = 20) -> dict:
    """Rebuild the old fast-mover detector as observation-only evidence.

    This is intentionally separate from fund-first recommendation authority. It
    looks for upper-limit style momentum setups so we can measure whether the old
    edge was regime-specific without letting it dilute the main recommendation
    list or bypass fund/admission/risk gates.
    """
    enabled_markets = enabled_markets or {"KR", "US"}
    markets = {str(m).upper() for m in enabled_markets}
    suffix_filter = []
    if "KR" in markets:
        suffix_filter.append("symbol LIKE '%.KS' OR symbol LIKE '%.KQ'")
    if "US" in markets:
        suffix_filter.append("symbol NOT LIKE '%.KS' AND symbol NOT LIKE '%.KQ' AND symbol NOT LIKE '^%'")
    where = " OR ".join(f"({x})" for x in suffix_filter) or "1=1"
    symbols = [
        r["symbol"] for r in conn.execute(
            f"""
            SELECT symbol, MAX(date) AS latest_date
            FROM price_bars
            WHERE timeframe='1d' AND ({where})
            GROUP BY symbol
            HAVING COUNT(*) >= 65
            ORDER BY latest_date DESC, symbol ASC
            LIMIT 1800
            """
        ).fetchall()
    ]
    candidates = []
    for symbol in symbols:
        rows = conn.execute(
            """
            SELECT date, open, high, low, close, volume
            FROM price_bars
            WHERE symbol=? AND timeframe='1d'
            ORDER BY date DESC
            LIMIT 80
            """,
            (symbol,),
        ).fetchall()
        rows = list(reversed(rows))
        if len(rows) < 61:
            continue
        closes = [_scout_float(r["close"]) for r in rows]
        highs = [_scout_float(r["high"]) or _scout_float(r["close"]) for r in rows]
        lows = [_scout_float(r["low"]) or _scout_float(r["close"]) for r in rows]
        vols = [_scout_float(r["volume"]) or 0.0 for r in rows]
        if not closes[-1] or not closes[-2] or not closes[-6] or not closes[-21]:
            continue
        close = closes[-1]
        ret_1d = round((close / closes[-2] - 1) * 100, 2)
        ret_5d = round((close / closes[-6] - 1) * 100, 2)
        ret_20d = round((close / closes[-21] - 1) * 100, 2)
        high_20 = max(highs[-20:])
        high_60 = max(highs[-60:])
        near_20_high = round((close / high_20 - 1) * 100, 2) if high_20 else None
        near_60_high = round((close / high_60 - 1) * 100, 2) if high_60 else None
        avg_vol20 = sum(vols[-21:-1]) / 20 if sum(vols[-21:-1]) else 0.0
        vol_surge = round(vols[-1] / avg_vol20, 2) if avg_vol20 else None
        day_range_pct = round((highs[-1] / lows[-1] - 1) * 100, 2) if lows[-1] else None
        close_pos = round((close - lows[-1]) / (highs[-1] - lows[-1]) * 100, 2) if highs[-1] and lows[-1] and highs[-1] > lows[-1] else None
        market = market_of(symbol)
        if market not in markets:
            continue
        score = 0.0
        reasons = []
        if ret_1d >= 5:
            score += min(20, ret_1d * 1.2); reasons.append("strong_1d_move")
        if ret_5d >= 8:
            score += min(22, ret_5d * 0.9); reasons.append("5d_momentum")
        if ret_20d >= 15:
            score += min(20, ret_20d * 0.45); reasons.append("20d_momentum")
        if vol_surge is not None and vol_surge >= 1.8:
            score += min(18, vol_surge * 4.0); reasons.append("volume_surge")
        if near_60_high is not None and near_60_high >= -3:
            score += 12; reasons.append("near_60d_high")
        if close_pos is not None and close_pos >= 70:
            score += 8; reasons.append("close_near_day_high")
        if day_range_pct is not None and day_range_pct >= 10:
            score += 4; reasons.append("wide_range_attention")
        limit_up_proxy = (market == "KR" and ret_1d >= 25) or (market == "US" and ret_1d >= 18)
        if limit_up_proxy:
            score += 15; reasons.append("limit_up_proxy")
        if ret_20d >= 45 and (vol_surge or 0) >= 3.5:
            score -= 10; reasons.append("late_chase_risk")
        if score < 38:
            continue
        candidates.append({
            "symbol": symbol,
            "name": display_name(symbol),
            "market": market,
            "trade_date": rows[-1]["date"],
            "close": close,
            "score": round(score, 2),
            "return_1d_pct": ret_1d,
            "return_5d_pct": ret_5d,
            "return_20d_pct": ret_20d,
            "volume_surge_vs_20d": vol_surge,
            "near_20d_high_pct": near_20_high,
            "near_60d_high_pct": near_60_high,
            "day_range_pct": day_range_pct,
            "close_position_in_day_range_pct": close_pos,
            "limit_up_proxy": bool(limit_up_proxy),
            "reasons": reasons[:8],
            "authority": "observation_only_no_buy_authority",
            "tracking_policy": "compare next_1d_3d_5d_20d outcomes against fund_first recommendations before promotion",
        })
    candidates.sort(key=lambda x: (x.get("limit_up_proxy"), x.get("score") or 0, x.get("return_5d_pct") or 0), reverse=True)
    out = {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "mode": "momentum_scout_observation_only",
        "source": "price_bars_fast_mover_rebuild",
        "authority": "separate_from_fund_first_recommendations_no_order_no_threshold_override",
        "candidate_count": len(candidates),
        "items": candidates[:limit],
        "proposal_link": {
            "title": "Restore old upper-limit / fast-mover edge as a separate scout",
            "reason": "User observed pre fund-first system found several limit-up style names; preserve edge without weakening main fund-first gates.",
            "action": "Track as tail/momentum scout and evaluate hit-rate/excess return separately before any promotion.",
        },
    }
    for out_path in (Path('/tmp/momentum_scout_latest.json'), ROOT / 'static' / 'momentum_scout_latest.json'):
        out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    return out

def main():
    ap=argparse.ArgumentParser(description='Generate benchmark-aware paper stock recommendations from active validated strategies')
    ap.add_argument('--limit',type=int,default=10, help='Legacy total limit fallback')
    ap.add_argument('--per-market-limit',type=int,default=10, help='Keep this many recommendations per market so KR/US dropdowns both have candidates')
    ap.add_argument('--output',default='/tmp/recommendations_latest.json')
    ap.add_argument('--publish-latest', action='store_true', help='Publish this run to DB/static official latest artifacts. Standalone tests should omit this.')
    ap.add_argument('--markets', default=None, help='Comma-separated research markets to spend recommendation resources on; defaults to config market_scope.')
    args=ap.parse_args(); init_db()
    enabled_markets=parse_markets(args.markets)
    committee_fund_universe_symbols=committee_fund_universe_seed_symbols(40)
    fund_recommendation_symbols=fund_recommendation_seed_symbols(40)
    fund_consensus_symbols=fund_consensus_seed_symbols(40)
    fund_seed_symbols=committee_fund_universe_symbols or fund_recommendation_symbols or fund_consensus_symbols
    fund_seed_source='committee_fund_universe' if committee_fund_universe_symbols else ('fund_recommendation_consensus' if fund_recommendation_symbols else ('fund_symbol_consensus' if fund_consensus_symbols else 'none'))
    if fund_seed_symbols:
        # The final recommendation surface is fund-consensus led below; avoid
        # spending the required-agent timeout scoring the full research universe
        # only to discard non-fund-seed candidates afterward.
        active_symbols=filter_symbols(sorted(set(fund_seed_symbols)), enabled_markets)
    else:
        # No fund authority means no user-facing recommendation list. Strategy, mover,
        # and investor-flow candidates belong in research/validation artifacts instead.
        active_symbols=[]
    registry_rows=list_strategy_registry()
    strict_active_strategies=[r for r in registry_rows if r['status']=='active' and filter_logics([r.get('logic')], enabled_markets)]
    repair_lane_strategies=[r for r in registry_rows if r.get('status') in ('repair_active','validation_active') and filter_logics([r.get('logic')], enabled_markets)]
    active_strategies=strict_active_strategies or repair_lane_strategies
    repair_strategy_mode=bool(repair_lane_strategies and not strict_active_strategies)
    if not active_strategies:
        # If profit guards demote every active paper strategy, keep a tiny repair-watch
        # universe so recommendations remain validation/exit-retest aware instead of
        # disappearing completely. These gates are severe_tail_or_ev and are forced to
        # watch/research-only downstream; they are not buy approvals.
        repair_candidates=[r for r in registry_rows if r.get('status') in ('probation','watch') and filter_logics([r.get('logic')], enabled_markets) and strategy_success_gate(r.get('logic')).get('severe_tail_or_ev_guard')]
        repair_candidates=sorted(repair_candidates, key=lambda r: (float(r.get('recent_avg_excess_return_pct') or 0), float(r.get('avg_excess_return_pct') or 0), int(r.get('samples') or 0)), reverse=True)
        active_strategies=repair_candidates[:3]
        repair_strategy_mode=bool(active_strategies)
    short_horizon_profiles=latest_short_horizon_profile()
    conn=sqlite3.connect(get_settings().database_path, timeout=30); conn.row_factory=sqlite3.Row
    recs=[]
    for s in active_symbols:
        r=recommend(conn,s,active_strategies,short_horizon_profiles)
        if r: recs.append(r)
    previous_selected=latest_selected_recommendations(conn)
    conn.close(); recs.sort(key=recommendation_rank_key, reverse=True)
    fund_seed_set=set(fund_seed_symbols)
    research_watch_items=[]
    if fund_seed_set:
        # The primary recommendation surface is fund-consensus led. Strategy
        # candidates still run as guardrail/context evidence, but they should
        # not fill empty slots on the current user-facing recommendation list.
        fund_primary_recs=[
            r for r in recs
            if r.get('symbol') in fund_seed_set
            and (r.get('validation_basis') or {}).get('recommendation_source_model') == 'fund_consensus_primary_committee_reviewed'
        ]
        enforce_fund_admission_watch_only(fund_primary_recs)
        main_surface_recs, research_watch_items=split_main_and_research_watch(fund_primary_recs)
        selected=top_by_market(main_surface_recs, args.per_market_limit, previous_selected) if args.per_market_limit else main_surface_recs[:args.limit]
    else:
        selected=[]
    enforce_audit_repair_watch_only(selected, repair_strategy_mode)
    enforce_fund_admission_watch_only(selected)
    run_at=datetime.now(timezone.utc).isoformat()
    if args.publish_latest:
        recommendation_changes=save_recommendation_history(run_at, selected)
        export_recommendation_history_static(recommendation_changes)
    else:
        recommendation_changes={'change_count':0,'bucket_changes':[],'new_symbols':[],'removed_symbols':[],'policy':'standalone_recommendation_run_not_published_to_history'}
    candidate_market_counts={m: sum(1 for x in recs if x.get('market') == m) for m in ('KR','US')}
    selected_market_counts={m: sum(1 for x in selected if x.get('market') == m) for m in ('KR','US')}
    scout_conn=sqlite3.connect(get_settings().database_path, timeout=30); scout_conn.row_factory=sqlite3.Row
    try:
        momentum_scout=build_momentum_scout(scout_conn, enabled_markets, limit=20)
    finally:
        scout_conn.close()
    surface_state=recommendation_surface_state(selected, fund_seed_symbols)
    status=surface_state['contract_status']
    warnings=[]
    if not active_strategies: warnings.append('no active strategy context available')
    elif repair_strategy_mode: warnings.append('repair_watch_strategy_mode: active strategies demoted by profit guard; using low-weight watch-only repair signals')
    if not selected: warnings.append('no fund-primary recommendations selected; strategy fallback suppressed')
    missing_meta=sum(1 for x in selected if not x.get('market') or not x.get('logic') or not x.get('strategy_id'))
    if missing_meta: warnings.append(f'{missing_meta} selected recommendations missing audit metadata')
    weak_win_count=sum(1 for item in selected if ((item.get('validation_basis') or {}).get('avg_excess_win_rate_pct') or 0) < 52)
    aggregate_quality_notes=[]
    if selected and weak_win_count / len(selected) >= 0.8:
        aggregate_quality_notes.append({'code':'weak_excess_win_rate','label':'상위 전략 초과승률이 전반적으로 낮음','detail':f'{weak_win_count}/{len(selected)} selected below 52%; candidate ranking/validation priority에만 반영'})
    fund_seed_selected_count=sum(1 for x in selected if x.get('symbol') in fund_seed_set)
    if fund_seed_symbols and fund_seed_selected_count == 0:
        aggregate_quality_notes.append({'code':'fund_recommendation_seeds_not_selected','label':'고수익 paper fund 후보가 최종 추천 컷에 들지 못함','detail':'fund seeds entered candidate universe and scoring, but no current strategy/review signal survived audit/risk prerequisites'})
    strip_stale_watch_critic_warning(selected)
    packet={'run_at':run_at,'mode':'검증결과_기반_현재_종목추천','org_profile':org_profile(),'real_trading':False,'recommendation_surface':surface_state,'active_strategy_count':len(strict_active_strategies),'repair_active_strategy_count':len(repair_lane_strategies),'effective_strategy_count':len(active_strategies),'repair_strategy_mode':repair_strategy_mode,'market_counts':selected_market_counts,'candidate_market_counts':candidate_market_counts,'committee_fund_universe_seed_count':len(committee_fund_universe_symbols),'fund_recommendation_seed_count':len(fund_recommendation_symbols),'fund_consensus_seed_count':len(fund_consensus_symbols),'fund_seed_source':fund_seed_source,'fund_recommendation_seed_selected_count':fund_seed_selected_count,'per_market_limit':args.per_market_limit,'market_scope':scope_summary(enabled_markets),'recommendation_changes':recommendation_changes,'aggregate_quality_notes':aggregate_quality_notes,'surface_policy':'main_excludes_rejected_non_positive_and_falling_knife_quarantine; zero eligible rows is an explicit safe abstention, not an execution failure','research_watch_count':len(research_watch_items),'research_watch_items':research_watch_items,'momentum_scout':{'candidate_count':momentum_scout.get('candidate_count',0),'top_items':momentum_scout.get('items',[])[:5],'artifact_path':'/tmp/momentum_scout_latest.json','authority':momentum_scout.get('authority')},'items':selected}
    packet.update(generation_identity())
    attach_contract(packet, 'recommendation_agent', status=status, inputs={'limit': args.limit, 'per_market_limit': args.per_market_limit, 'market_scope': scope_summary(enabled_markets)}, outputs={'item_count': len(selected), 'research_watch_count': len(research_watch_items), 'market_counts': selected_market_counts, 'candidate_market_counts': candidate_market_counts, 'recommendation_changes': recommendation_changes}, metrics={'active_strategy_count': len(strict_active_strategies), 'repair_active_strategy_count': len(repair_lane_strategies), 'effective_strategy_count': len(active_strategies), 'repair_strategy_mode': repair_strategy_mode, 'candidate_count': len(recs), 'selected_count': len(selected), 'research_watch_count': len(research_watch_items), 'falling_knife_quarantine_count': sum(1 for x in research_watch_items if 'falling_knife_quarantine' in (x.get('surface_exclusion_reasons') or [])), 'committee_fund_universe_seed_count': len(committee_fund_universe_symbols),'fund_consensus_seed_count': len(fund_consensus_symbols), 'missing_metadata_count': missing_meta, 'recommendation_change_count': recommendation_changes.get('change_count', 0), 'recommendation_bucket_change_count': len(recommendation_changes.get('bucket_changes') or [])}, warnings=warnings, next_actions=['Refresh fund consensus before recommendations; keep strategy candidates in research artifacts only.'] if not fund_seed_symbols else [])
    if not args.publish_latest:
        packet.setdefault('warnings', []).append('standalone_run_not_published_to_static_or_db_latest')
    rendered_packet = json.dumps(packet, ensure_ascii=False, indent=2)
    Path(args.output).write_text(rendered_packet, encoding='utf-8')
    if args.publish_latest:
        save_recommendation_run(packet, artifact_path=args.output)
        (ROOT / 'static' / 'recommendations_latest.json').write_text(rendered_packet, encoding='utf-8')
        export_recommendations_status(packet)
    print(json.dumps(packet,ensure_ascii=False,indent=2))

if __name__=='__main__': main()
