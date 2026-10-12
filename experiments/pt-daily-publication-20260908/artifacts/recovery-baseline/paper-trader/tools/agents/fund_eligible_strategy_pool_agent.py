#!/usr/bin/env python3
from __future__ import annotations

import collections
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.database import latest_artifact, list_strategy_registry, save_latest_artifact
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.indicator_taxonomy import classify_indicator_logic
from tools.agents.lib.runtime import read_json, write_json

TARGET_ACTIVE = 100
FAMILY_CAP = 30
FAMILY_FLOOR = 2


def load(path: str | Path, default=None):
    try:
        payload = latest_artifact(Path(path).name.removesuffix('.json'))
        if payload is not None:
            return payload
    except Exception:
        pass
    try:
        return read_json(path)
    except Exception:
        return default if default is not None else {}


def as_float(value, default=0.0):
    try:
        return float(value)
    except Exception:
        return default


def as_int(value, default=0):
    try:
        return int(float(value))
    except Exception:
        return default


def family_for_logic(logic: str) -> str:
    logic = str(logic or '')
    lower = logic.lower()
    meta = classify_indicator_logic(logic) or {}
    indicator_family = str(meta.get('indicator_family') or '').lower()
    if 'issue' in lower or 'event' in lower or 'theme' in lower:
        return 'event_issue'
    if 'defensive' in lower or 'lowvol' in lower or 'low_vol' in lower or 'dividend' in lower:
        return 'defensive'
    if 'value' in lower or 'valuation' in lower or 'garp' in lower:
        return 'value'
    if 'quality' in lower or 'roe' in lower or 'profit' in lower:
        return 'quality'
    if 'volume' in lower or 'supply_close' in lower:
        return 'volume_surge'
    if 'breakout' in lower:
        return 'breakout'
    if 'volatility' in lower or 'squeeze' in lower:
        return 'volatility'
    if 'momentum' in lower or 'relative_strength' in lower or 'rs_' in lower:
        return 'momentum'
    if 'trend' in lower or 'ma_' in lower or indicator_family == 'trend':
        return 'trend'
    if 'range' in lower or 'rsi' in lower or 'reversion' in lower or 'pullback' in lower:
        return 'mean_reversion'
    return indicator_family or 'general'


def role_family(role: str) -> str:
    return family_for_logic(str(role or ''))


def style_family(style: str) -> str:
    style = str(style or '').lower()
    mapping = {
        'garp': 'value',
        'value': 'value',
        'quality': 'quality',
        'financial_safety': 'defensive',
        'dividend': 'defensive',
        'defensive': 'defensive',
        'volume_surge': 'volume_surge',
        'breakout': 'breakout',
        'momentum': 'momentum',
        'trend': 'trend',
        'volatility': 'volatility',
    }
    return mapping.get(style, family_for_logic(style))


def role_quality_index(perf: dict) -> dict:
    by_family = collections.defaultdict(list)
    by_style = collections.defaultdict(list)
    for row in perf.get('strategy_role_quality') or []:
        if not isinstance(row, dict):
            continue
        by_family[role_family(row.get('strategy_role'))].append(dict(row))
    for row in perf.get('style_strategy_role_quality') or []:
        if not isinstance(row, dict):
            continue
        style = str(row.get('style') or 'unknown')
        by_style[style].append(dict(row))
        by_family[role_family(row.get('strategy_role'))].append(dict(row))

    def sort_rows(rows):
        return sorted(
            rows,
            key=lambda r: (
                as_float(r.get('avg_return_pct'), -999),
                as_float(r.get('positive_rate_pct')),
                as_int(r.get('trade_count')),
            ),
            reverse=True,
        )

    return {
        'by_family': {k: sort_rows(v) for k, v in by_family.items()},
        'by_style': {k: sort_rows(v) for k, v in by_style.items()},
    }


def family_role_boost(family: str, index: dict) -> float:
    rows = (index.get('by_family') or {}).get(family) or []
    if not rows:
        return 0.0
    best = rows[0]
    return max(-8.0, min(12.0, as_float(best.get('avg_return_pct')) * 0.35 + as_float(best.get('positive_rate_pct')) * 0.04))


def score_strategy(row: dict, family: str, index: dict) -> float:
    samples = as_int(row.get('samples'))
    avg = as_float(row.get('avg_excess_return_pct'))
    recent = as_float(row.get('recent_avg_excess_return_pct'))
    success = as_float(row.get('success_rate_pct'))
    recent_success = as_float(row.get('recent_success_rate_pct'))
    summary = row.get('summary') or {}
    quality = as_float(summary.get('aggregate_quality_score'))
    expected = as_float(summary.get('expected_excess_value_pct'))
    p10 = as_float(summary.get('p10_excess_return_pct'))
    signal_rate = as_float(summary.get('signal_rate_pct'))
    payoff = summary.get('payoff_profile') or {}
    payoff_class = payoff.get('class')
    status = row.get('status')
    score = 0.0
    score += min(18.0, samples / 550.0)
    score += max(-25.0, min(18.0, avg * 3.5))
    score += max(-20.0, min(14.0, recent * 2.5))
    score += max(-6.0, min(10.0, (success - 35.0) * 0.25))
    score += max(-5.0, min(8.0, (recent_success - 35.0) * 0.20))
    score += max(-15.0, min(15.0, expected * 2.0))
    score += max(-10.0, min(8.0, (p10 + 12.0) * 0.7))
    score += min(12.0, quality * 0.08)
    score += family_role_boost(family, index)
    if payoff_class == 'high_conviction':
        score += 8.0
    elif payoff_class == 'asymmetric_alpha':
        score += 5.0
    elif payoff_class == 'fragile_alpha':
        score += 2.0
    if status in ('active', 'repair_active', 'validation_active'):
        score += 5.0
    elif status == 'watch':
        score += 2.0
    elif status == 'hold':
        score -= 4.0
    if signal_rate and signal_rate < 2:
        score -= 6.0
    return round(score, 2)


def classify_lane(row: dict, score: float) -> tuple[str, str]:
    samples = as_int(row.get('samples'))
    avg = as_float(row.get('avg_excess_return_pct'))
    recent = as_float(row.get('recent_avg_excess_return_pct'))
    summary = row.get('summary') or {}
    expected = as_float(summary.get('expected_excess_value_pct'))
    p10 = as_float(summary.get('p10_excess_return_pct'))
    reason = str(row.get('reason') or '')
    if samples < 30:
        return 'candidate', 'not enough validation samples for fund eligible pool'
    if 'data leak' in reason.lower() or 'lookahead' in reason.lower():
        return 'retired', 'invalidated by data-leak/lookahead concern'
    if avg <= -6 and recent <= -6 and expected <= -5 and p10 <= -15:
        return 'archive', 'weak in aggregate, recent window, expected value, and tail risk'
    return 'fund_eligible_active', 'selected for fund-eligible active strategy shelf; context only, not direct recommendation authority'


def compact_strategy(row: dict, family: str, score: float, lane: str, lane_reason: str) -> dict:
    summary = row.get('summary') or {}
    payoff = summary.get('payoff_profile') or {}
    return {
        'logic': row.get('logic'),
        'family': family,
        'fund_eligible_lane': lane,
        'fund_eligible_score': score,
        'lane_reason': lane_reason,
        'registry_status': row.get('status'),
        'registry_reason': row.get('reason'),
        'samples': as_int(row.get('samples')),
        'success_rate_pct': row.get('success_rate_pct'),
        'avg_excess_return_pct': row.get('avg_excess_return_pct'),
        'recent_success_rate_pct': row.get('recent_success_rate_pct'),
        'recent_avg_excess_return_pct': row.get('recent_avg_excess_return_pct'),
        'expected_excess_value_pct': summary.get('expected_excess_value_pct'),
        'p10_excess_return_pct': summary.get('p10_excess_return_pct'),
        'signal_rate_pct': summary.get('signal_rate_pct'),
        'aggregate_quality_score': summary.get('aggregate_quality_score'),
        'payoff_class': payoff.get('class'),
        'technical_signal_role': summary.get('technical_signal_role') or payoff.get('technical_signal_role'),
        'position_size_hint': summary.get('position_size_hint') or payoff.get('position_size_hint'),
        'policy': 'fund_eligible_strategy_context_only_no_direct_recommendation_authority',
    }


def strategy_expansion_burst() -> dict:
    profile = load(ROOT / 'configs' / 'org_profile.json', {})
    strategy_profile = (profile.get('strategy') or {}) if isinstance(profile, dict) else {}
    enabled = bool(strategy_profile.get('strategy_expansion_burst_enabled'))
    until = str(strategy_profile.get('strategy_expansion_burst_until') or '')[:10]
    active = False
    if enabled and until:
        try:
            active = datetime.now(timezone.utc).date().isoformat() <= until
        except Exception:
            active = enabled
    return {
        'active': active,
        'enabled': enabled,
        'until': until or None,
        'mode': strategy_profile.get('strategy_expansion_mode') or 'normal',
        'target_registry_count': as_int(strategy_profile.get('strategy_expansion_target_registry_count'), 180),
        'target_active_shelf': as_int(strategy_profile.get('strategy_expansion_target_active_shelf'), TARGET_ACTIVE),
        'min_family_candidates': as_int(strategy_profile.get('strategy_expansion_min_family_candidates'), 8),
        'validation_batch': as_int(strategy_profile.get('strategy_expansion_validation_batch'), 0),
        'discovery_batch': as_int(strategy_profile.get('strategy_expansion_discovery_batch'), 0),
        'current_recommendation_batch': as_int(strategy_profile.get('strategy_expansion_current_recommendation_batch'), 0),
        'protected_families': strategy_profile.get('strategy_expansion_protected_families') or [],
        'generation_suppressed_families': strategy_profile.get('strategy_expansion_generation_suppressed_families') or [],
        'policy': strategy_profile.get('strategy_expansion_policy'),
    }


def main():
    strategies = list_strategy_registry()
    perf = load('/tmp/fund_performance_evaluator_latest.json', {})
    expansion_burst = strategy_expansion_burst()
    index = role_quality_index(perf)
    rows = []
    for row in strategies:
        family = family_for_logic(row.get('logic'))
        score = score_strategy(row, family, index)
        lane, reason = classify_lane(row, score)
        rows.append(compact_strategy(row, family, score, lane, reason))

    by_family = collections.defaultdict(list)
    for row in rows:
        by_family[row['family']].append(row)
    selected = []
    selected_keys = set()

    for family, fam_rows in sorted(by_family.items()):
        candidates = [r for r in fam_rows if r['fund_eligible_lane'] == 'fund_eligible_active']
        candidates = sorted(candidates, key=lambda r: (r['fund_eligible_score'], r['samples']), reverse=True)
        floor_count = min(FAMILY_FLOOR, len(candidates))
        for row in candidates[:floor_count]:
            selected.append(row)
            selected_keys.add(row['logic'])

    remaining = sorted(
        [r for r in rows if r['fund_eligible_lane'] == 'fund_eligible_active' and r['logic'] not in selected_keys],
        key=lambda r: (r['fund_eligible_score'], r['samples']),
        reverse=True,
    )
    family_counts = collections.Counter(r['family'] for r in selected)
    for row in remaining:
        if len(selected) >= TARGET_ACTIVE:
            break
        if family_counts[row['family']] >= FAMILY_CAP:
            row['fund_eligible_lane'] = 'conditional_watch'
            row['lane_reason'] = f'family cap {FAMILY_CAP} reached; kept as conditional context'
            continue
        selected.append(row)
        selected_keys.add(row['logic'])
        family_counts[row['family']] += 1

    for row in rows:
        if row['logic'] not in selected_keys and row['fund_eligible_lane'] == 'fund_eligible_active':
            row['fund_eligible_lane'] = 'conditional_watch'
            row['lane_reason'] = 'outside target active pool; preserved as conditional context'

    by_style = {}
    for style, role_rows in (index.get('by_style') or {}).items():
        families = [role_family(r.get('strategy_role')) for r in role_rows[:10]]
        style_candidates = [r for r in selected if r['family'] in set(families) or r['family'] == style_family(style)]
        by_style[style] = sorted(style_candidates, key=lambda r: (r['fund_eligible_score'], r['samples']), reverse=True)[:20]

    lane_counts = collections.Counter(r['fund_eligible_lane'] for r in rows)
    family_summary = {
        family: {
            'total': len(fam_rows),
            'fund_eligible_active': sum(1 for r in fam_rows if r['fund_eligible_lane'] == 'fund_eligible_active'),
            'conditional_watch': sum(1 for r in fam_rows if r['fund_eligible_lane'] == 'conditional_watch'),
            'archive': sum(1 for r in fam_rows if r['fund_eligible_lane'] == 'archive'),
            'candidate': sum(1 for r in fam_rows if r['fund_eligible_lane'] == 'candidate'),
            'top_active': [r['logic'] for r in sorted(fam_rows, key=lambda r: (r['fund_eligible_lane'] == 'fund_eligible_active', r['fund_eligible_score']), reverse=True)[:5]],
        }
        for family, fam_rows in sorted(by_family.items())
    }
    packet = {
        'run_at': datetime.now(timezone.utc).isoformat(),
        'mode': 'fund_eligible_strategy_pool',
        'real_trading': False,
        'authority': 'context_only_no_direct_recommendation_or_order_authority',
        'target_active_count': TARGET_ACTIVE,
        'family_cap': FAMILY_CAP,
        'family_floor': FAMILY_FLOOR,
        'policy': 'maintain a bounded strategy shelf that funds may reference; strategy definitions are preserved separately from recommendation authority',
        'strategy_expansion_burst': expansion_burst,
        'summary': {
            'strategy_count': len(rows),
            'fund_eligible_active_count': sum(1 for r in rows if r['fund_eligible_lane'] == 'fund_eligible_active'),
            'conditional_watch_count': lane_counts.get('conditional_watch', 0),
            'archive_count': lane_counts.get('archive', 0),
            'candidate_count': lane_counts.get('candidate', 0),
            'retired_count': lane_counts.get('retired', 0),
            'family_count': len(by_family),
            'top_families': dict(collections.Counter(r['family'] for r in selected).most_common()),
        },
        'family_summary': family_summary,
        'fund_eligible_active_strategies': sorted([r for r in rows if r['fund_eligible_lane'] == 'fund_eligible_active'], key=lambda r: (r['fund_eligible_score'], r['samples']), reverse=True),
        'conditional_watch_strategies': sorted([r for r in rows if r['fund_eligible_lane'] == 'conditional_watch'], key=lambda r: (r['fund_eligible_score'], r['samples']), reverse=True),
        'archive_strategies': sorted([r for r in rows if r['fund_eligible_lane'] == 'archive'], key=lambda r: (r['samples'], r['fund_eligible_score']), reverse=True),
        'candidate_strategies': sorted([r for r in rows if r['fund_eligible_lane'] == 'candidate'], key=lambda r: r['logic'] or ''),
        'by_style': by_style,
        'next_actions': [
            'Use fund_eligible_active_strategies as the bounded strategy shelf for fund/style learning only.',
            'Generate new strategies only for families whose active shelf remains below target or lacks diversity.',
            'Archive does not delete definitions; retired should be reserved for duplicate, invalid, or structurally harmful logic.',
        ],
    }
    attach_contract(
        packet,
        'fund_eligible_strategy_pool_agent',
        status='ok',
        outputs={'fund_eligible_active_count': packet['summary']['fund_eligible_active_count'], 'strategy_count': len(rows), 'strategy_expansion_burst_active': bool(expansion_burst.get('active'))},
        metrics=packet['summary'],
        warnings=[],
        next_actions=packet['next_actions'],
    )
    save_latest_artifact('fund_eligible_strategy_pool_latest', packet, artifact_path='/tmp/fund_eligible_strategy_pool_latest.json', status='ok', summary=str(packet.get('summary') or '')[:1000])
    write_json('/tmp/fund_eligible_strategy_pool_latest.json', packet)
    write_json(ROOT / 'static/fund_eligible_strategy_pool_latest.json', packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
