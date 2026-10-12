"""Compact context contracts for the research pipeline.

Keep domain-facing read-order, compact recommendation status, audit status,
and local delegation contracts out of the pipeline runner. The orchestrator
should execute agents; this module defines the small artifacts other agents/UI
should read before opening large debug payloads.
"""
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
from tools.agents.lib.pipeline_state import recommendation_aggregation

ROOT = Path(__file__).resolve().parents[3]
OPERATING_OBJECTIVE = ROOT / "configs" / "operating_objective.json"


def load_operating_objective(path: Path = OPERATING_OBJECTIVE) -> dict:
    payload = json.loads(path.read_text(encoding="utf-8"))
    objective = payload.get("current_objective") or {}
    required = ("id", "status", "bottleneck", "started_on", "review_by", "decision_to_change", "primary_metric")
    if payload.get("schema") != "paper_trader.operating_objective.v1":
        raise ValueError("invalid paper-trader operating objective schema")
    if not payload.get("mission") or len(payload.get("guardrails") or []) < 3:
        raise ValueError("paper-trader mission and guardrails are required")
    if any(not objective.get(key) for key in required):
        raise ValueError("paper-trader current objective is incomplete")
    if len(objective.get("countermetrics") or []) < 3 or len(objective.get("sample_paths") or []) < 2:
        raise ValueError("paper-trader objective requires countermetrics and alternate sample paths")
    if "threshold relaxation" not in str(objective.get("failure_rule") or ""):
        raise ValueError("paper-trader objective must fail without threshold relaxation")
    return payload

def compact_value(value, *, list_limit: int = 5, depth: int = 2):
    if depth <= 0:
        if isinstance(value, (dict, list)):
            return {'_type': type(value).__name__, '_count': len(value)}
        return value
    if isinstance(value, dict):
        out = {k: compact_value(v, list_limit=list_limit, depth=depth - 1) for k, v in list(value.items())[:20]}
        if len(value) > 20:
            out['_truncated_keys'] = len(value) - 20
        return out
    if isinstance(value, list):
        out = [compact_value(v, list_limit=list_limit, depth=depth - 1) for v in value[:list_limit]]
        if len(value) > list_limit:
            out.append({'_truncated_items': len(value) - list_limit})
        return out
    if isinstance(value, str) and len(value) > 500:
        return value[:500] + '...'
    return value


def _allow_fields(value: dict, fields: tuple[str, ...]) -> dict:
    return {key: value.get(key) for key in fields if value.get(key) not in (None, {}, [])}


def compact_kis_market_context(value: dict) -> dict:
    """Expose market-only KIS context; never pass through account/order fields."""
    if not isinstance(value, dict):
        return {}
    quote = value.get('quote_reference') or {}
    quote_context = quote.get('quote_context') or {}
    flow = value.get('flow_context') or {}
    risk = value.get('risk_context') or {}
    opinion = value.get('sellside_opinion') or {}
    flow_fields = ('kind', 'source', 'investor', 'foreign_net_buy_qty', 'program_net_buy_qty', 'foreign_holding_rate', 'flags', 'authority')
    risk_fields = ('kind', 'source', 'flags', 'vi_code', 'overtime_vi_code', 'market_warning_code', 'short_over', 'short_sale_available', 'authority')
    opinion_fields = ('firm', 'opinion', 'rating', 'target_price', 'published_at')
    return {
        **_allow_fields(value, ('authority',)),
        'quote_reference': {
            **_allow_fields(quote, ('symbol', 'regular_close', 'after_hours_close', 'reference_close', 'reference_session')),
            'quote_context': _allow_fields(quote_context, (
                'previous_day_change', 'previous_day_change_pct', 'accumulated_volume', 'accumulated_trading_value',
                'foreign_holding_rate', 'foreign_net_buy_qty', 'program_net_buy_qty', 'vi_code',
                'overtime_vi_code', 'market_warning_code', 'short_over', 'short_sale_available',
                'representative_market', 'sector_name', 'stock_code',
            )),
        } if quote else {},
        'flow_context': {
            **_allow_fields(flow, ('symbol', 'authority')),
            'contexts': [_allow_fields(row, flow_fields) for row in (flow.get('contexts') or [])[:5] if isinstance(row, dict)],
            'summary': _allow_fields(flow.get('summary') or {}, ('flags', 'foreign_net_buy_qty', 'program_net_buy_qty')),
        } if flow else {},
        'risk_context': {
            **_allow_fields(risk, ('symbol', 'authority')),
            'contexts': [_allow_fields(row, risk_fields) for row in (risk.get('contexts') or [])[:5] if isinstance(row, dict)],
            'summary': _allow_fields(risk.get('summary') or {}, ('flags',)),
        } if risk else {},
        'sellside_opinion': {
            **_allow_fields(opinion, ('symbol', 'authority')),
            'opinions': [_allow_fields(row, opinion_fields) for row in (opinion.get('opinions') or [])[:5] if isinstance(row, dict)],
        } if opinion else {},
    }


def compact_investor_flow_context(value: dict) -> dict:
    if not isinstance(value, dict):
        return {}
    return {
        **_allow_fields(value, ('symbol', 'authority', 'investors')),
        'sources': [
            _allow_fields(row, ('investor', 'rank', 'source', 'asof_date'))
            for row in (value.get('sources') or [])[:5]
            if isinstance(row, dict)
        ],
    }


def recommendation_summary_fields(item: dict) -> dict:
    """Keep the human reason/risk contract while dropping the full verbose payload."""
    if not isinstance(item, dict):
        return {'reason_summary': '', 'risk_summary': ''}
    human=item.get('human_summary') or {}
    presentation=item.get('presentation') or {}
    newbie=(item.get('newbie_reason') or presentation.get('newbie_reason') or human.get('newbie_reason') or {})
    raw=str(item.get('recommendation_reason') or '').strip()
    reason=raw.split('위원회 해석:', 1)[0].strip()
    if not reason:
        reason=str(newbie.get('why_watched_or_recommended') or human.get('why_now') or '').strip()
    key_evidence=[str(x).strip() for x in (newbie.get('key_evidence') or []) if str(x).strip()][:2]
    if reason and key_evidence and not raw:
        reason=f"{reason} 핵심 근거: {' · '.join(key_evidence)}"
    if not reason:
        evidence=item.get('evidence') or item.get('reasons') or item.get('reason_codes') or []
        reason=str(evidence[0] if isinstance(evidence, list) and evidence else evidence or '').strip()
    risk=str(newbie.get('main_risk') or human.get('main_risk') or '').strip()
    if not risk:
        notes=item.get('risk_notes') or []
        risk=str(notes[0] if isinstance(notes, list) and notes else notes or '').strip()
    return {
        'reason_summary': reason[:500],
        'risk_summary': risk.replace('관망 이유: ', '', 1)[:300],
    }


def _compact_string_list(value, *, limit: int = 6) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item)[:500] for item in value[:limit] if item not in (None, '')]


def _brief_sentence(value, *, limit: int = 240) -> str:
    text = ' '.join(str(value or '').split()).strip()
    if not text:
        return ''
    for marker in ('。', '. ', '! ', '? '):
        if marker in text:
            text = text.split(marker, 1)[0].rstrip('.!?。') + (marker.strip() if marker.strip() in ('!', '?') else '.')
            break
    return text[:limit]


def _positive_number(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def recommendation_decision_brief(item: dict) -> dict:
    """Build the final, authority-safe card contract after every downstream gate."""
    if not isinstance(item, dict):
        item = {}
    vb = item.get('validation_basis') or {}
    presentation = item.get('presentation') or {}
    newbie = item.get('newbie_reason') or presentation.get('newbie_reason') or {}
    trade_eligible = item.get('trade_eligible') is True
    declared_bucket = item.get('recommendation_bucket') or item.get('bucket') or item.get('action') or 'watch'
    lane = 'paper_candidate' if trade_eligible else ('rejected' if declared_bucket == 'rejected' else ('research_watch' if declared_bucket == 'research_watch' else 'watch'))
    blockers = vb.get('promotion_blockers') or presentation.get('primary_blockers') or []
    blocker_rows = [row for row in blockers if isinstance(row, dict)]
    source_blocker_codes = {'fund_source_integrity', 'fund_admission_incomplete', 'fund_admission_blocked', 'source_integrity_blocked', 'pit_coverage_incomplete'}
    blocker = next((row for row in blocker_rows if row.get('code') in source_blocker_codes and row.get('severity') == 'block'), None)
    blocker = blocker or next((row for row in blocker_rows if row.get('severity') == 'block' and row.get('code') != 'not_buy_zone_action'), None)
    blocker = blocker or next((row for row in blocker_rows if row.get('code') != 'not_buy_zone_action'), None)
    if blocker:
        primary_blocker = {
            'code': blocker.get('code') or 'blocked',
            'label': blocker.get('label') or '승인 조건 미충족',
            'detail': blocker.get('detail'),
            'severity': blocker.get('severity') or 'block',
            'source': 'validation_basis.promotion_blockers',
        }
    else:
        fallback = (presentation.get('primary_blockers') or item.get('risk_notes') or ['현재 paper 매수 승인 조건을 충족하지 못했습니다.'])[0]
        primary_blocker = {'code': 'trade_authority_unavailable', 'label': _brief_sentence(fallback), 'detail': None, 'severity': 'block', 'source': 'presentation'}

    fund_rec = vb.get('fund_recommendation_consensus') or {}
    facts = []
    fund_count = int(fund_rec.get('buy_fund_count') or 0)
    weighted = float(fund_rec.get('weighted_score') or 0)
    if fund_count > 0:
        facts.append({'code': 'fund_support', 'label': 'Fund 관찰', 'value': f'{fund_count}곳 · 가중 {weighted:.1f}', 'tone': 'good' if weighted > 0 else 'neutral', 'source': 'fund_recommendation_consensus'})
    sample_count = vb.get('symbol_validation_sample_count')
    if sample_count is not None:
        facts.append({'code': 'validation_samples', 'label': '종목 표본', 'value': str(sample_count), 'tone': 'neutral', 'source': 'validation_basis'})
    excess = vb.get('avg_active_excess_return_pct')
    if excess is not None:
        facts.append({'code': 'active_excess', 'label': '시장 대비 성과', 'value': f'{float(excess):.2f}%', 'tone': 'good' if float(excess) > 0 else 'bad', 'source': 'validation_basis'})
    if len(facts) < 3 and item.get('market_regime_label'):
        facts.append({'code': 'market_regime', 'label': '시장 국면', 'value': str(item.get('market_regime_label')), 'tone': 'neutral', 'source': 'market_regime'})

    entry_plan = item.get('entry_plan') or vb.get('entry_plan') or {}
    analysis = _positive_number(item.get('last_price') or item.get('analysis_price') or vb.get('analysis_price'))
    entry = _positive_number(item.get('target_buy_price') or item.get('entry_price') or entry_plan.get('target_buy_price'))
    entry_upper = _positive_number(entry_plan.get('acceptable_entry_upper'))
    chase = _positive_number(entry_plan.get('chase_above_price'))
    stop = _positive_number(item.get('stop_reference') or item.get('stop_price') or entry_plan.get('stop_reference'))
    targets = [_positive_number(item.get(key)) for key in ('target_1', 'target_2', 'target_3')]
    invalid_reasons = []
    if entry is not None and stop is not None and stop >= entry:
        invalid_reasons.append('무효화 기준이 관찰 진입 기준보다 높거나 같습니다')
    if entry is not None and entry_upper is not None and entry_upper < entry:
        invalid_reasons.append('허용 상단이 관찰 진입 기준보다 낮습니다')
    if entry_upper is not None and chase is not None and chase < entry_upper:
        invalid_reasons.append('추격 금지 기준이 허용 상단보다 낮습니다')
    valid_targets = [value for value in targets if value is not None]
    if entry is not None and valid_targets and (valid_targets[0] <= entry or valid_targets != sorted(valid_targets)):
        invalid_reasons.append('목표 가격 순서가 관찰 진입 기준과 일치하지 않습니다')
    scenario_status = 'unavailable' if entry is None or stop is None else ('invalid' if invalid_reasons else 'valid')
    price_scenario = {
        'status': scenario_status,
        'kind': 'paper_plan' if trade_eligible else 'research_hypothesis',
        'label': 'Paper 진입 계획' if trade_eligible else '관찰 시나리오 · 주문 지시 아님',
        'invalid_reasons': invalid_reasons,
    }
    if scenario_status == 'valid':
        price_scenario.update({'analysis_price': analysis, 'entry': entry, 'entry_upper': entry_upper, 'chase_above': chase, 'targets': valid_targets, 'invalidation_price': stop})

    reference_target = valid_targets[0] if valid_targets else None
    reference_reasons = []
    if analysis is None or reference_target is None or stop is None:
        reference_status = 'unavailable'
        reference_reasons.append('기준가·목표가·손절가 중 일부가 없습니다')
    else:
        if reference_target <= analysis:
            reference_reasons.append('참고 목표가가 기준가보다 높지 않습니다')
        if stop >= analysis:
            reference_reasons.append('참고 손절가가 기준가보다 낮지 않습니다')
        reference_status = 'invalid' if reference_reasons else 'valid'
    price_reference = {
        'status': reference_status,
        'kind': 'current_price_reference',
        'position_side': 'long',
        'label': '현재 기준 참고값 · 진입·주문·손절 주문 기준 아님',
        'asof': item.get('latest_price_date') or item.get('analysis_price_date') or (entry_plan.get('fund_price_consensus') or {}).get('asof_date'),
        'invalid_reasons': reference_reasons,
    }
    if reference_status == 'valid':
        price_reference.update({'analysis_price': analysis, 'target_price': reference_target, 'stop_price': stop})

    summary = recommendation_summary_fields(item)
    why_now = _brief_sentence(newbie.get('why_watched_or_recommended') or summary.get('reason_summary'))
    if not trade_eligible and ('매수 합의' in why_now or ('paper fund' in why_now.lower() and weighted <= 0)):
        why_now = 'Fund 후보 신호가 포착됐지만 최종 승인 조건을 충족하지 못해 연구 관찰합니다.'
    changes = [_brief_sentence(value) for value in (newbie.get('what_would_change_decision') or presentation.get('next_checks') or []) if _brief_sentence(value)][:3]
    return {
        'schema': 'paper_trader.recommendation_decision_brief.v1',
        'lane': lane,
        'authority': {
            'state': 'paper_candidate' if trade_eligible else 'none',
            'trade_eligible': trade_eligible,
            'visibility_authority': item.get('visibility_authority') or ('paper_only' if trade_eligible else 'none'),
            'label': 'Paper 검토 후보 · 주문 권한 없음' if trade_eligible else '연구 관찰 · 주문 권한 없음',
            'paper_only': True,
            'prohibited_action': '이 화면에서 증권사 주문을 실행하지 않습니다.',
        },
        'status_label': item.get('recommendation_bucket_label') or item.get('action_label') or lane,
        'why_now': why_now or '현재 신호를 연구 관찰 중입니다.',
        'primary_blocker': primary_blocker,
        'key_facts': facts[:3],
        'what_changes_decision': changes,
        'freshness': {
            'price_asof': item.get('latest_price_date') or item.get('analysis_price_date'),
            'market_regime': item.get('market_regime_label') or vb.get('market_regime_label'),
            'source_model': item.get('recommendation_source_model') or vb.get('recommendation_source_model'),
        },
        'price_scenario': price_scenario,
        'price_reference': price_reference,
    }


def compact_recommendation_presentation(value: dict) -> dict:
    """Keep the compact monitor's presentation schema type-stable."""
    if not isinstance(value, dict):
        return {}
    audit = value.get('audit_summary') or {}
    newbie = value.get('newbie_reason') or {}
    target_adjustment = value.get('target_adjustment_summary') or {}
    return {
        **_allow_fields(value, ('headline', 'decision_summary', 'decision_label', 'status_line')),
        **{
            key: _compact_string_list(value.get(key))
            for key in ('positive_factors', 'primary_blockers', 'next_checks')
            if isinstance(value.get(key), list)
        },
        **({'audit_summary': {
            **_allow_fields(audit, ('min_quality_score', 'penalty_total')),
            'flags': _compact_string_list(audit.get('flags'), limit=8),
        }} if isinstance(audit, dict) and audit else {}),
        **({'newbie_reason': {
            **_allow_fields(newbie, ('headline', 'why_watched_or_recommended', 'main_risk', 'plain_korean', 'safety_note')),
            'key_evidence': _compact_string_list(newbie.get('key_evidence')),
            'what_would_change_decision': _compact_string_list(newbie.get('what_would_change_decision')),
        }} if isinstance(newbie, dict) and newbie else {}),
        **({'target_adjustment_summary': compact_value(target_adjustment, depth=2)} if isinstance(target_adjustment, dict) and target_adjustment else {}),
    }


def compact_recommendation_item(item: dict) -> dict:
    if not isinstance(item, dict):
        return {'_type': type(item).__name__}
    evidence = item.get('evidence') or item.get('reasons') or item.get('reason_codes') or []
    if isinstance(evidence, list):
        evidence = evidence[:3]
    validation_basis = item.get('validation_basis') or {}
    fund_consensus = validation_basis.get('fund_consensus') or {}
    fund_rec = validation_basis.get('fund_recommendation_consensus') or {}
    fund_price = validation_basis.get('fund_price_consensus') or {}
    fund_style = validation_basis.get('fund_style_consensus') or {}
    entry_plan = item.get('entry_plan') or validation_basis.get('entry_plan') or {}
    confidence_grade = item.get('confidence_grade')
    if isinstance(confidence_grade, dict):
        confidence_grade = {
            'level': confidence_grade.get('level'),
            'label': confidence_grade.get('label'),
        }
    def include_top(key: str, *, depth: int = 2, list_limit: int = 5):
        value = item.get(key)
        return {key: compact_value(value, list_limit=list_limit, depth=depth)} if value not in (None, {}, []) else {}

    def include_basis(key: str, *, depth: int = 2, list_limit: int = 5):
        value = validation_basis.get(key)
        return {key: compact_value(value, list_limit=list_limit, depth=depth)} if value not in (None, {}, []) else {}

    return {
        'symbol': item.get('symbol'),
        'name': item.get('name') or item.get('symbol_name'),
        'market': item.get('market'),
        'action': item.get('action'),
        'action_label': item.get('action_label'),
        'recommendation_bucket': item.get('recommendation_bucket') or item.get('bucket'),
        'recommendation_bucket_label': item.get('recommendation_bucket_label'),
        'bucket': item.get('recommendation_bucket') or item.get('bucket'),
        'score': item.get('score'),
        'confidence_grade': confidence_grade,
        'last_price': item.get('last_price') or item.get('analysis_price') or validation_basis.get('analysis_price') or fund_rec.get('last_price'),
        'latest_price_date': item.get('latest_price_date') or item.get('analysis_price_date') or fund_price.get('asof_date') or entry_plan.get('fund_price_consensus', {}).get('asof_date'),
        'entry_price': item.get('entry_price') or item.get('target_buy_price') or item.get('buy_price') or entry_plan.get('target_buy_price'),
        'target_buy_price': item.get('target_buy_price') or entry_plan.get('target_buy_price'),
        'target_1': item.get('target_1') or item.get('conservative_target_price') or item.get('target_price'),
        'target_2': item.get('target_2') or item.get('adjusted_target_price') or item.get('target_price'),
        'target_3': item.get('target_3') or item.get('optimistic_target_price') or item.get('target_price'),
        'target_price': item.get('target_1') or item.get('target_price') or item.get('target_return_price'),
        'stop_reference': item.get('stop_reference') or item.get('stop_price'),
        'upside_1_pct': item.get('upside_1_pct') or item.get('upside_target_1_pct'),
        'upside_2_pct': item.get('upside_2_pct') or item.get('upside_target_2_pct'),
        'upside_3_pct': item.get('upside_3_pct') or item.get('upside_target_3_pct'),
        'upside_pct': item.get('upside_pct'),
        'downside_stop_pct': item.get('downside_stop_pct'),
        'expected_period': item.get('expected_period'),
        'strategy_id': item.get('strategy_id') or item.get('logic'),
        'trade_eligible': item.get('trade_eligible'),
        'visibility_authority': item.get('visibility_authority'),
        'recommendation_reason': str(item.get('recommendation_reason') or '')[:1000],
        'market_regime_label': item.get('market_regime_label') or validation_basis.get('market_regime_label'),
        'decision_brief': recommendation_decision_brief(item),
        **recommendation_summary_fields(item),
        **include_top('reasons', depth=1, list_limit=5),
        **include_top('risk_notes', depth=1, list_limit=5),
        **include_top('market_context', depth=2),
        **include_top('market_issue_context', depth=2),
        **include_top('mover_context', depth=2),
        **include_top('regime_fit', depth=3),
        **include_top('regime_gate', depth=2),
        **({'kis_market_context': compact_kis_market_context(item.get('kis_market_context'))} if item.get('kis_market_context') else {}),
        **include_top('investment_committee', depth=3, list_limit=8),
        **include_top('trade_gate', depth=2),
        **include_top('portfolio_risk', depth=2),
        **include_top('critic', depth=2, list_limit=6),
        **include_top('disclosure_risk', depth=2),
        **include_top('financial_quality', depth=2),
        **include_top('valuation_metrics', depth=2),
        **include_top('target_return_adjustment', depth=2),
        **include_top('short_horizon_profile', depth=2),
        **include_top('weighted_strategy_consensus', depth=2),
        **include_top('strategy_consensus', depth=2),
        **include_top('recommendation_opinions', depth=2, list_limit=8),
        **include_top('technical_risk_context', depth=2),
        **include_top('technical_signal_role', depth=2),
        **include_top('highlight_targets', depth=1, list_limit=8),
        **include_top('best_logic', depth=1),
        **include_top('committee_rationale', depth=1),
        **include_top('committee_posture', depth=1),
        **include_top('posture_reason', depth=1),
        'entry_plan': compact_value(entry_plan, depth=2),
        'validation_basis': {
            **({'entry_plan': compact_value(entry_plan, depth=2)} if entry_plan else {}),
            **include_basis('avg_active_excess_return_pct'),
            **include_basis('avg_excess_win_rate_pct'),
            **include_basis('positive_symbol_edge_count'),
            **include_basis('symbol_validation_sample_count'),
            **include_basis('audit_quality_flags', depth=1, list_limit=8),
            **include_basis('audit_quality_min_score'),
            **include_basis('audit_reliability_contract', depth=2),
            **include_basis('audit_reliability_tags', depth=1, list_limit=8),
            **include_basis('promotion_blockers', depth=2, list_limit=8),
            **include_basis('validation_gap_context', depth=3, list_limit=8),
            **include_basis('market_context', depth=2),
            **include_basis('market_context_score_boost'),
            **include_basis('mover_context', depth=2),
            **include_basis('market_regime_label'),
            **include_basis('regime_fit', depth=3),
            **include_basis('weighted_strategy_consensus', depth=2),
            **include_basis('technical_risk_context', depth=2),
            **include_basis('technical_signal_role', depth=2),
            **include_basis('short_horizon_profile', depth=2),
            **include_basis('target_adjustments', depth=2, list_limit=6),
            **include_basis('target_adjustment_count'),
            **include_basis('target_adjustment_applied_count'),
            **include_basis('valuation_metrics', depth=2),
            **include_basis('financial_supports', depth=1, list_limit=6),
            **include_basis('financial_warnings', depth=1, list_limit=6),
            **include_basis('indicator_roles', depth=2),
            **include_basis('indicator_guard_flags', depth=1, list_limit=8),
            **include_basis('primary_trade_evidence', depth=2, list_limit=6),
            **include_basis('investor_flow_status'),
            **({'investor_flow_seed_context': compact_investor_flow_context(validation_basis.get('investor_flow_seed_context'))} if validation_basis.get('investor_flow_seed_context') else {}),
            **include_basis('investor_flow_seed_adjustment_pct'),
            **include_basis('supply_close_score_adjustment', depth=3, list_limit=8),
            **include_basis('supply_close_score_adjustment_pct'),
            **include_basis('supply_close_base_adjustment_pct'),
            **include_basis('supply_close_context', depth=3),
            **include_basis('supply_close_explanation', depth=1),
            **include_basis('next_trade_issue_context', depth=2),
            **include_basis('strategy_context_router', depth=2),
            **({'fund_consensus': compact_value(fund_consensus, list_limit=8, depth=2)} if fund_consensus else {}),
            **({'fund_recommendation_consensus': compact_value(fund_rec, list_limit=8, depth=2)} if fund_rec else {}),
            **({'fund_price_consensus': compact_value(fund_price, list_limit=8, depth=2)} if fund_price else {}),
            **({'fund_style_consensus': compact_value(fund_style, list_limit=8, depth=2)} if fund_style else {}),
            **({'fund_consensus_score_boost': validation_basis.get('fund_consensus_score_boost')} if validation_basis.get('fund_consensus_score_boost') is not None else {}),
            **({'fund_recommendation_score_boost': validation_basis.get('fund_recommendation_score_boost')} if validation_basis.get('fund_recommendation_score_boost') is not None else {}),
            **({'fund_style_consensus_boost_total': validation_basis.get('fund_style_consensus_boost_total')} if validation_basis.get('fund_style_consensus_boost_total') is not None else {}),
            **({'fund_consensus_review_candidate': validation_basis.get('fund_consensus_review_candidate')} if validation_basis.get('fund_consensus_review_candidate') is not None else {}),
            **({'recommendation_source_model': validation_basis.get('recommendation_source_model')} if validation_basis.get('recommendation_source_model') else {}),
            **({'decision_evidence_links': compact_value(validation_basis.get('decision_evidence_links'), depth=2)} if validation_basis.get('decision_evidence_links') else {}),
        },
        'presentation': compact_recommendation_presentation(item.get('presentation') or {}),
        'gate': compact_value(item.get('gate') or item.get('risk_gate') or item.get('committee') or {}, depth=1),
        'evidence': compact_value(evidence, list_limit=3, depth=1),
    }


def compact_optional_watch_step(step: dict, report: dict) -> dict:
    warnings = list(step.get('warnings') or [])
    org_summary = report.get('org_improvement_summary') or {}
    org_healthy = org_summary.get('evaluator_verdict') == 'healthy'
    if step.get('agent') == 'executive_director' and org_healthy:
        warnings = [
            'organization status watch: org evaluator is healthy; supervisor escalation is non-blocking'
            if str(w).startswith('organization status action_required') or str(w).startswith('organization status degraded')
            else w
            for w in warnings
        ]
    return {
        'agent': step.get('agent'),
        'status': step.get('status'),
        'warnings': compact_value(warnings, list_limit=5, depth=1),
    }


def _load_previous_context(path: Path = Path('/tmp/context_goal_latest.json')) -> dict:
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _later_than(actual: object, predicted: object) -> bool:
    try:
        actual_at = datetime.fromisoformat(str(actual).replace('Z', '+00:00'))
        predicted_at = datetime.fromisoformat(str(predicted).replace('Z', '+00:00'))
        return actual_at > predicted_at
    except (TypeError, ValueError):
        return False


def build_context_goal_artifacts(
    report: dict,
    recs: dict,
    audit: dict,
    steps: list[dict],
    status: str,
    summary: str,
    next_actions: list[str],
    *,
    previous_context: dict | None = None,
) -> tuple[dict, dict, dict, dict]:
    operating_objective = load_operating_objective()
    failed_steps = [x for x in steps if x.get('returncode') != 0 or str(x.get('status') or '').startswith('failed')]
    required_failed_steps = [x for x in failed_steps if x.get('required', True)]
    degraded_steps = [x for x in steps if x.get('status') == 'degraded']
    required_degraded_steps = [x for x in degraded_steps if x.get('required', True)]
    optional_watch_steps = [x for x in degraded_steps if x.get('required') is False]
    previous_context = _load_previous_context() if previous_context is None else previous_context
    previous_prediction = ((previous_context or {}).get('continuity') or {}).get('next_run_prediction') or {}
    run_at = report.get('run_at')
    objective_id = (operating_objective.get('current_objective') or {}).get('id')
    evidence_ref = (
        f"research_org_reports:research_pipeline:{report.get('report_id')}"
        if report.get('report_id')
        else '/tmp/research_pipeline_latest.json'
    )
    current_measurement = {
        'status': status,
        'required_failure_count': len(required_failed_steps),
        'required_degraded_count': len(required_degraded_steps),
    }
    prior_is_valid = all(previous_prediction.get(key) for key in ('recorded_at', 'metric', 'expected_relation', 'falsifier'))
    if prior_is_valid and _later_than(run_at, previous_prediction.get('recorded_at')):
        prediction_result = (
            'matched'
            if status == 'ok' and not required_failed_steps and not required_degraded_steps
            else 'contradicted'
        )
        previous_run_comparison = {
            'state': 'observed',
            'observed_at': run_at,
            'expected': {
                'metric': previous_prediction.get('metric'),
                'relation': previous_prediction.get('expected_relation'),
            },
            'actual_observation': current_measurement,
            'result': prediction_result,
            'evidence_refs': list(dict.fromkeys([
                *list(previous_prediction.get('evidence_refs') or []),
                evidence_ref,
            ])),
        }
    else:
        previous_run_comparison = {
            'state': 'bootstrap_no_prior_prediction',
            'observed_at': run_at,
            'actual_observation': current_measurement,
            'result': 'inconclusive',
            'evidence_refs': [evidence_ref],
        }
    next_run_prediction = {
        'recorded_at': run_at,
        'metric': 'required_pipeline_health',
        'expected_relation': 'required failures and required degraded stages remain 0, with pipeline status ok',
        'falsifier': 'any required stage fails or degrades, or pipeline status is not ok',
        'evidence_refs': [evidence_ref],
    }
    changed = recs.get('recommendation_changes') or {}
    items = recs.get('items') or []
    audit_summary = audit.get('summary') or {}
    artifact_refs = {
        'suborg_compact': {'path': '/tmp/research_org_suborg_summary_latest.json', 'purpose': 'department-level compact contracts; read this before full artifacts'},
        'research_queue': {'path': '/tmp/research_queue_latest.json', 'purpose': 'research queue when recommendations are rejected or not trade-eligible'},
        'pipeline_full': {'path': '/tmp/research_pipeline_latest.json', 'purpose': 'full debug payload; avoid unless diagnosing pipeline internals'},
        'recommendations_full': {'path': '/tmp/recommendations_latest.json', 'purpose': 'full recommendation cards; prefer compact API/status first'},
        'audit_full': {'path': '/tmp/recommendation_audit_latest.json', 'purpose': 'paged audit source; prefer compact status or API filters first'},
        'audit_raw_full': {'path': '/tmp/recommendation_audit_full_latest.json', 'purpose': 'large raw audit artifact; do not read directly in LLM context'},
        'agent_task_state': {'path': '/tmp/agent_task_state_latest.json', 'purpose': 'shared orchestration lifecycle state; owner/status/attempt/check handoff'},
    }
    recommendations_status = {
        'run_at': recs.get('run_at'),
        'status': recs.get('status') or 'ok',
        'item_count': len(items),
        'market_counts': recs.get('market_counts'),
        'active_strategy_count': recs.get('active_strategy_count'),
        'effective_strategy_count': recs.get('effective_strategy_count'),
        'repair_active_strategy_count': recs.get('repair_active_strategy_count'),
        'bucket_counts': {k: sum(1 for r in items if r.get('recommendation_bucket') == k) for k in ('approved','watch','research_watch','rejected')},
        'change_summary': {
            'change_count': changed.get('change_count'),
            'new_symbols': changed.get('new_symbols') or [],
            'removed_symbols': changed.get('removed_symbols') or [],
            'action_changes': compact_value(changed.get('action_changes') or [], list_limit=5, depth=2),
            'bucket_changes': compact_value(changed.get('bucket_changes') or changed.get('post_committee_bucket_changes') or [], list_limit=8, depth=2),
        },
        'quality_notes': compact_value(recs.get('aggregate_quality_notes') or [], list_limit=5, depth=2),
        'top_items': [compact_recommendation_item(item) for item in items[:20]],
        'artifact_refs': {'full': artifact_refs['recommendations_full']},
    }
    recommendations_status.update(recommendation_aggregation(recs))
    if recommendations_status['aggregation_status'] == 'unknown':
        recommendations_status['status'] = recs.get('status') or 'unknown'
    audit_status = {
        'run_at': audit.get('run_at'),
        'status': audit.get('status') or ((audit.get('contract') or {}).get('status')),
        'latest_cutoff': audit.get('latest_cutoff'),
        'items_total_filtered': audit.get('items_total_filtered'),
        'items_total_audited': audit.get('items_total_audited'),
        'items_total_candidate_buy_zone': audit.get('items_total_candidate_buy_zone'),
        'items_preview_filter': audit.get('items_preview_filter'),
        'action_counts': compact_value(audit.get('action_counts') or {}, depth=1),
        'preview_count': len(audit.get('items') or []),
        'best_logic': audit_summary.get('best_logic'),
        'best': compact_value(audit_summary.get('best') or {}, depth=2),
        'quality_flags': compact_value((audit_summary.get('best') or {}).get('quality_flags') or [], list_limit=8, depth=1),
        'strategy_trust_improvement_plan': compact_value(audit_summary.get('strategy_trust_improvement_plan') or {}, depth=3, list_limit=6),
        'artifact_refs': {'paged': artifact_refs['audit_full'], 'raw_full': artifact_refs['audit_raw_full']},
    }
    context_goal = {
        'schema': 'paper_trader.context_goal.v2',
        'goal': operating_objective['mission'],
        'mission': operating_objective['mission'],
        'directional_aspiration': operating_objective['directional_aspiration'],
        'current_objective': operating_objective['current_objective'],
        'guardrails': operating_objective['guardrails'],
        'diagnostic_instruction': 'Read compact status first; open full artifacts only for explicit diagnosis.',
        'run_at': report.get('run_at'),
        'status': status,
        'summary': summary,
        'next_actions': next_actions[:5],
        'read_order': ['/tmp/research_pipeline_status.json','/tmp/research_org_suborg_summary_latest.json','/tmp/research_queue_latest.json','/tmp/context_goal_latest.json','/tmp/recommendations_status_latest.json','/tmp/audit_status_latest.json','agent_runs DB / paged APIs','full artifacts only for targeted debugging'],
        'compact_contracts': {
            'suborgs': artifact_refs['suborg_compact'],
            'research_queue': artifact_refs['research_queue'],
        },
        'pipeline': {
            'agent_count': len(steps),
            'failure_count': len(failed_steps),
            'degraded_count': len(required_degraded_steps),
            'optional_watch_count': len(optional_watch_steps),
            'failed_or_degraded': [{'agent': x.get('agent'), 'status': x.get('status'), 'returncode': x.get('returncode'), 'required': x.get('required'), 'warnings': compact_value(x.get('warnings') or [], list_limit=5, depth=1)} for x in (failed_steps + required_degraded_steps)[:12]],
            'optional_watch_agents': [compact_optional_watch_step(x, report) for x in optional_watch_steps[:12]],
            'selected_batch_size': report.get('selected_batch_size'),
            'data_refresh_mode': report.get('data_refresh_mode'),
        },
        'recommendations': {
            'item_count': recommendations_status['item_count'],
            'bucket_counts': recommendations_status['bucket_counts'],
            'market_counts': recommendations_status['market_counts'],
            'change_count': recommendations_status['change_summary']['change_count'],
        },
        'audit': {
            'best_logic': audit_status['best_logic'],
            'latest_cutoff': audit_status['latest_cutoff'],
            'preview_count': audit_status['preview_count'],
            'quality_flags': audit_status['quality_flags'],
            'trust_improvement_plan': audit_status['strategy_trust_improvement_plan'],
        },
        'artifact_refs': artifact_refs,
        'continuity': {
            'schema': 'paper_trader.pipeline_continuity.v1',
            'authority_delta': 'none',
            'evidence_archive': [{
                'kind': 'original_artifact',
                'ref': evidence_ref,
                'retrievable': True,
                'untrusted_content': True,
                'summary_only': False,
            }],
            'belief_state': {
                'guide_ref': 'configs/operating_objective.json',
                'working_ref': '/tmp/context_goal_latest.json',
                'revision_policy': 'GUIDE changes only after repeated evidence; WORKING changes every observed run.',
            },
            'previous_run_comparison': previous_run_comparison,
            'next_run_prediction': next_run_prediction,
            'handoff_checkpoint': {
                'version': 1,
                'captured_at': run_at,
                'objective': objective_id,
                'confirmed': [current_measurement],
                'unknowns': ['whether the next independent run will satisfy the recorded prediction'],
                'next_action': 'compare the next pipeline observation with next_run_prediction before revising GUIDE',
                'evidence_refs': [evidence_ref],
                'authority_delta': 'none',
            },
        },
    }
    local_llm_delegation = {
        'schema': 'paper_trader.local_llm_delegation.v1',
        'goal': 'Delegate bounded review slices that can change the current objective decision; live orders require Bayman approval in the main control path.',
        'run_at': report.get('run_at'),
        'status': status,
        'safety_boundary': {
            'allowed': ['historical research review', 'paper recommendation critique', 'artifact summarization', 'proposal-only improvement ideas'],
            'forbidden': ['unapproved real trading', 'unapproved broker/order endpoints', 'credential handling', 'direct production mutation'],
        },
        'shared_inputs': [
            '/tmp/research_pipeline_status.json',
            '/tmp/context_goal_latest.json',
            '/tmp/recommendations_status_latest.json',
            '/tmp/audit_status_latest.json',
            '/tmp/local_llm_delegation_latest.json',
            '/tmp/agent_task_state_latest.json',
        ],
        'output_contract': {
            'format': 'json',
            'required_keys': ['task_id', 'owner', 'status', 'verification_gate', 'findings', 'evidence_refs', 'next_action'],
            'status_values': ['queued', 'in_progress', 'routine', 'needs_human_review', 'proposal_only', 'blocked', 'completed', 'failed'],
            'lifecycle_keys': ['owner', 'lease_expires_at', 'attempt', 'verification_gate', 'result_artifact', 'escalation_reason'],
            'max_findings': 5,
        },
        'delegation_queue': [
            {
                'task_id': 'pipeline_health_review',
                'owner': 'unassigned',
                'status': 'queued',
                'lease_expires_at': None,
                'attempt': 0,
                'verification_gate': 'research_pipeline_status.status in {ok, needs_attention} and required failure evidence summarized',
                'result_artifact': None,
                'escalation_reason': None,
                'purpose': 'Check failures, skips, drift, and degraded agents from compact status only.',
                'inputs': ['/tmp/research_pipeline_status.json', '/tmp/context_goal_latest.json', '/tmp/agent_task_state_latest.json'],
                'notify_if': ['failure_count > 0', 'consecutive_failures > 0', 'unexpected degraded required agent'],
            },
            {
                'task_id': 'recommendation_drift_review',
                'owner': 'unassigned',
                'status': 'queued',
                'lease_expires_at': None,
                'attempt': 0,
                'verification_gate': 'recommendations_status change_summary reviewed and top item entry fields present',
                'result_artifact': None,
                'escalation_reason': None,
                'purpose': 'Review new/removed symbols, bucket moves, and top-card entry-plan sanity without opening full recommendations.',
                'inputs': ['/tmp/recommendations_status_latest.json'],
                'notify_if': ['new_symbols non-empty', 'large bucket churn', 'approved/research_watch inconsistency', 'entry plan missing on top items'],
            },
            {
                'task_id': 'audit_quality_review',
                'owner': 'unassigned',
                'status': 'queued',
                'lease_expires_at': None,
                'attempt': 0,
                'verification_gate': 'audit_status trust plan and sample counts reviewed',
                'result_artifact': None,
                'escalation_reason': None,
                'purpose': 'Judge whether current strategy trust labels, role profiles, and fund-routing evidence are weak, improving, or anomalous from compact audit status; prioritize strategy_trust_improvement_plan actions.',
                'inputs': ['/tmp/audit_status_latest.json'],
                'notify_if': ['quality_flags improve materially', 'best logic changes', 'positive excess appears', 'tail-risk anomaly appears', 'top trust-label action changes'],
            },
            {
                'task_id': 'org_improvement_review',
                'owner': 'unassigned',
                'status': 'queued',
                'lease_expires_at': None,
                'attempt': 0,
                'verification_gate': 'proposal includes file owner, acceptance criteria, and check command',
                'result_artifact': None,
                'escalation_reason': None,
                'purpose': 'Propose one concrete low-risk improvement linked to current_objective.id, its mission, and decision_to_change.',
                'inputs': ['/tmp/context_goal_latest.json', '/tmp/agent_task_state_latest.json'],
                'notify_if': ['non-trivial proposal with clear file target and verification gate'],
            },
        ],
        'routing': {
            'recommended_default': 'local_llm',
            'escalate_to_codex_when': ['code edit needed', 'large artifact diagnosis needed', 'conflicting evidence', 'production behavior change'],
            'local_llm_prompt_budget': 'Use only shared_inputs plus at most one task-specific compact API response.',
        },
    }
    return context_goal, recommendations_status, audit_status, local_llm_delegation

def build_fund_org_summary_artifact(report: dict) -> dict:
    # Older UI fallback read static/fund_org_summary_latest.json, which could drift from the
    # canonical pipeline packet and show stale top-fund data.
    fund_org_summary = report.get('fund_org_summary') or {}
    fund_registry_summary = fund_org_summary.get('registry') or {}
    fund_performance_summary = fund_org_summary.get('performance') or {}
    fund_risk_summary = fund_org_summary.get('risk') or {}
    fund_consensus_summary = fund_org_summary.get('consensus') or {}
    fund_recommendation_summary = fund_org_summary.get('recommendation_consensus') or {}
    registered_fund_count = int(fund_performance_summary.get('fund_count') or sum((fund_registry_summary.get('source_counts') or {}).values()) or 0)
    ranking_min_age_days = int(fund_performance_summary.get('ranking_min_age_days') or 0)
    ranking_eligible_count = int(fund_performance_summary.get('ranking_eligible_count') or fund_registry_summary.get('ranking_eligible_count') or 0)
    probation_count = int(fund_performance_summary.get('probation_count') or fund_registry_summary.get('probation_count') or 0)
    champion_count = int(fund_performance_summary.get('champion_count') or 0)
    candidate_count = int(fund_performance_summary.get('candidate_count') or 0)
    formal_evaluation_count = int(fund_performance_summary.get('formal_evaluation_count') or fund_performance_summary.get('fund_count') or 0)
    research_evaluation_count = int(fund_performance_summary.get('research_evaluation_count') or 0)
    core_operation_status = fund_performance_summary.get('core_operation_status') or ('normal' if formal_evaluation_count else ('safety_blocked_research_active' if research_evaluation_count else 'core_output_unavailable'))
    risk_finding_count = int(fund_risk_summary.get('finding_count') or 0)
    consensus_symbol_count = int(fund_consensus_summary.get('symbol_consensus_count') or 0)
    recommendation_consensus_count = int(fund_recommendation_summary.get('item_count') or 0)
    top_fund = fund_performance_summary.get('top_fund') or fund_registry_summary.get('top_fund') or {}
    top_fund_return = top_fund.get('return_pct')
    top_fund_mdd = top_fund.get('mdd_pct')
    component_effectiveness = [
        {
            'agent': 'fund_registry',
            'effectiveness': 'high' if registered_fund_count >= 60 else ('medium' if registered_fund_count else 'low'),
            'evidence': {'registered_fund_count': registered_fund_count, 'source_counts': fund_registry_summary.get('source_counts')},
            'recommendation': 'Keep as fund sub-org inventory spine; it gives the rest of the organization a stable unit to evaluate.',
        },
        {
            'agent': 'fund_performance_evaluator',
            'effectiveness': 'high' if champion_count or candidate_count >= 5 else ('watch' if research_evaluation_count else 'low'),
            'evidence': {'ranking_min_age_days': ranking_min_age_days, 'ranking_eligible_count': ranking_eligible_count, 'formal_evaluation_count': formal_evaluation_count, 'research_evaluation_count': research_evaluation_count, 'core_operation_status': core_operation_status, 'probation_count': probation_count, 'champion_count': champion_count, 'candidate_count': candidate_count, 'top_fund_return_pct': top_fund_return},
            'recommendation': 'Keep formal admission strict; when PIT evidence blocks league admission, continue zero-authority research evaluation without feeding ranking, recommendation, committee, allocation, or order paths.',
        },
        {
            'agent': 'fund_risk_guardian',
            'effectiveness': 'medium' if registered_fund_count else 'low',
            'evidence': {'risk_finding_count': risk_finding_count, 'top_fund_mdd_pct': top_fund_mdd},
            'recommendation': 'Effective as a guardrail; paper-event/MDD findings cap consensus weight and future allocation rather than excluding funds outright.',
        },
        {
            'agent': 'fund_consensus',
            'effectiveness': 'medium' if consensus_symbol_count else ('watch' if registered_fund_count else 'low'),
            'evidence': {'symbol_consensus_count': consensus_symbol_count, 'top_styles': fund_consensus_summary.get('top_styles')},
            'recommendation': 'Keep style consensus active; symbol consensus remains proxy-driven until live holdings are deep enough.',
        },
        {
            'agent': 'fund_recommendation_consensus',
            'effectiveness': 'medium' if recommendation_consensus_count else 'watch',
            'evidence': {'item_count': recommendation_consensus_count, 'top_symbols': fund_recommendation_summary.get('top_symbols')},
            'recommendation': 'Useful as a primary view candidate source, but risk/committee gates must remain visible next to it.',
        },
    ]
    fund_org_packet={
        'schema': 'paper_trader.fund_suborg_summary.v1',
        'run_at': report.get('run_at'),
        'source': 'research_pipeline_latest',
        'suborg': 'fund_research_desk',
        'mode': 'paper_only_fund_research',
        'real_trading': False,
        'status': 'ok' if registered_fund_count else 'not_ready',
        'authority': 'recommendation_overlay_only_no_orders',
        'summary': {
            'registered_fund_count': registered_fund_count,
            'ranking_min_age_days': ranking_min_age_days,
            'ranking_eligible_count': ranking_eligible_count,
            'probation_count': probation_count,
            'champion_count': champion_count,
            'candidate_count': candidate_count,
            'formal_evaluation_count': formal_evaluation_count,
            'research_evaluation_count': research_evaluation_count,
            'core_operation_status': core_operation_status,
            'research_authority_isolation_ok': bool(fund_performance_summary.get('research_authority_isolation_ok')),
            'risk_finding_count': risk_finding_count,
            'risk_guardrail_policy': 'fund risk findings cap consensus/allocation weight; they do not create standalone trade signals',
            'consensus_symbol_count': consensus_symbol_count,
            'recommendation_consensus_count': recommendation_consensus_count,
            'top_fund_id': top_fund.get('id'),
            'top_fund_return_pct': top_fund_return,
            'top_fund_mdd_pct': top_fund_mdd,
            'purpose_fit': 'fund sub-org is useful as a recommendation-quality engine, not as standalone trade authority',
        },
        'component_effectiveness': component_effectiveness,
        'artifact_refs': {
            'canonical': '/tmp/fund_suborg_summary_latest.json',
            'legacy_alias': '/tmp/fund_org_summary_latest.json',
            'registry': '/tmp/fund_registry_latest.json',
            'performance': '/tmp/fund_performance_evaluator_latest.json',
            'risk': '/tmp/fund_risk_guardian_latest.json',
            'consensus': '/tmp/fund_consensus_latest.json',
            'recommendation_consensus': '/tmp/fund_recommendation_consensus_latest.json',
            'trades': '/tmp/fund_trade_history_latest.json',
        },
        'ui_contract': {
            'primary_endpoint': '/api/research/fund/org/latest',
            'detail_endpoints': ['/api/research/fund/performance/latest', '/api/research/fund/trades/latest'],
        },
        'next_actions': [
            'Keep fund sub-org as a separate managed research unit with one summary contract.',
            'Use fund consensus as recommendation overlay only; do not bypass critic/risk/committee gates.',
            'Add concentration/exposure effectiveness metrics when live fund holdings are mature.',
        ],
        'fund_org_summary': fund_org_summary,
        'paper_fund_league_summary': report.get('paper_fund_league_summary') or {},
        'paper_fund_historical_replay_summary': report.get('paper_fund_historical_replay_summary') or {},
        'paper_fund_price_replay_summary': report.get('paper_fund_price_replay_summary') or {},
    }
    return fund_org_packet
