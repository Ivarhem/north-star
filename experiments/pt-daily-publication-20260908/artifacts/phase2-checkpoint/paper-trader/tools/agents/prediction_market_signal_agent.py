#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import write_json_and_static

OUT = Path('/tmp/prediction_market_signal_latest.json')
UA = 'paper_trader_prediction_market_research/0.1 read-only no-betting'

THEME_RULES = [
    ('geopolitical_risk', ['war', 'ceasefire', 'invasion', 'missile', 'israel', 'iran', 'russia', 'ukraine', 'china', 'taiwan', 'gaza', 'nato', '전쟁', '휴전', '이란', '이스라엘', '러시아', '우크라이나']),
    ('oil_energy', ['oil', 'crude', 'brent', 'wti', 'opec', 'gas', 'lng', 'hormuz', 'energy', '원유', '유가', '가스', '에너지']),
    ('rates_liquidity', ['fed', 'rate', 'rates', 'inflation', 'cpi', 'fomc', 'yield', '금리', '인플레', '물가']),
    ('election_policy', ['election', 'president', 'senate', 'house', 'trump', 'biden', 'democrat', 'republican', '선거', '대선']),
    ('sports_consumption', ['world cup', 'fifa', 'nba', 'nfl', 'mlb', 'uefa', 'olympic', 'sports', '월드컵', '스포츠']),
    ('crypto_risk', ['bitcoin', 'btc', 'ethereum', 'eth', 'crypto', 'solana', '가상자산', '비트코인']),
    ('ai_semiconductor', ['ai', 'nvidia', 'gpu', 'semiconductor', 'chip', 'tsmc', '반도체', '엔비디아']),
]

LOW_SIGNAL_PATTERNS = [
    r'\bcry\b',
    r'\bvs\b',
    r'\bgame\s+\d+\b',
    r'\bbo[357]\b',
    r'wimbledon',
    r'\blol:',
    r'mid-season invitational',
]

THEME_CHANNELS = {
    'geopolitical_risk': ['defense', 'energy', 'shipping', 'safe_haven', 'inflation'],
    'oil_energy': ['oil', 'refining', 'shipping', 'inflation', 'airline_cost'],
    'rates_liquidity': ['liquidity', 'growth_duration', 'brokerage', 'real_estate'],
    'election_policy': ['policy', 'regulation', 'defense', 'energy', 'healthcare'],
    'sports_consumption': ['media', 'advertising', 'consumer_discretionary', 'sports_betting'],
    'crypto_risk': ['crypto', 'risk_appetite', 'fintech'],
    'ai_semiconductor': ['semiconductor', 'ai_infrastructure', 'power_grid'],
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def fetch_json(url: str, timeout: int = 12) -> Any:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read(2_000_000).decode('utf-8', 'ignore'))


def as_float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    try:
        return float(value)
    except Exception:
        return None


def probability_from_values(*values: Any) -> float | None:
    vals = [as_float(v) for v in values]
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    v = vals[0]
    if v > 1.0:
        v = v / 100.0
    if v < 0 or v > 1:
        return None
    return round(v, 4)


def keyword_hit(text: str, key: str) -> bool:
    key_lower = key.lower()
    if re.fullmatch(r'[a-z0-9]+', key_lower):
        return re.search(rf'(?<![a-z0-9]){re.escape(key_lower)}(?![a-z0-9])', text) is not None
    return key_lower in text


def theme_for(text: str) -> tuple[str, list[str]]:
    lower = text.lower()
    hits = []
    for theme, keys in THEME_RULES:
        if any(keyword_hit(lower, k) for k in keys):
            hits.append(theme)
    if not hits:
        return 'uncategorized_event', []
    return hits[0], hits


def signal_quality(title: str, theme: str) -> str:
    lower = title.lower()
    if theme == 'uncategorized_event':
        return 'unclassified'
    if theme == 'sports_consumption' and any(re.search(pattern, lower) for pattern in LOW_SIGNAL_PATTERNS):
        return 'low_signal_sports_or_novelty'
    return 'thematic_event_probability'


def signal_rank(item: dict[str, Any]) -> tuple[float, float, float, float]:
    quality = item.get('signal_quality')
    theme = item.get('theme')
    quality_weight = 1.0 if quality == 'thematic_event_probability' else (0.2 if theme != 'uncategorized_event' else 0.0)
    theme_weight = 1.0 if theme in {'geopolitical_risk', 'oil_energy', 'rates_liquidity', 'election_policy', 'ai_semiconductor'} else 0.65 if theme in {'crypto_risk', 'sports_consumption'} else 0.1
    liquidity = min(float(item.get('volume_or_liquidity') or 0) / 1_000_000, 20.0) / 20.0
    delta = min(abs(float(item.get('probability_delta_24h') or 0)), 0.25) / 0.25
    probability = abs(float(item.get('probability') or 0.5) - 0.5) * 2
    score = quality_weight * (0.42 * theme_weight + 0.28 * delta + 0.2 * liquidity + 0.1 * probability)
    return (score, quality_weight, theme_weight, liquidity)


def normalize_market(source: str, row: dict[str, Any]) -> dict[str, Any] | None:
    if source == 'polymarket':
        title = row.get('question') or row.get('title') or row.get('slug')
        if not title:
            return None
        probability = probability_from_values(row.get('lastTradePrice'), row.get('bestAsk'), row.get('bestBid'))
        if probability is None:
            outcomes = row.get('outcomes')
            prices = row.get('outcomePrices')
            try:
                if isinstance(outcomes, str):
                    outcomes = json.loads(outcomes)
                if isinstance(prices, str):
                    prices = json.loads(prices)
                if isinstance(outcomes, list) and isinstance(prices, list) and outcomes:
                    yes_idx = next((i for i, x in enumerate(outcomes) if str(x).lower() in {'yes', 'y'}), 0)
                    probability = probability_from_values(prices[yes_idx])
            except Exception:
                probability = None
        volume = as_float(row.get('volume24hr') or row.get('volume') or row.get('liquidity'))
        url = 'https://polymarket.com/event/' + str(row.get('slug') or '') if row.get('slug') else 'https://polymarket.com/'
        close_time = row.get('endDate') or row.get('end_date')
    elif source == 'kalshi':
        title = row.get('title') or row.get('subtitle') or row.get('ticker')
        if not title:
            return None
        probability = probability_from_values(row.get('last_price'), row.get('yes_ask'), row.get('yes_bid'))
        volume = as_float(row.get('volume') or row.get('open_interest') or row.get('liquidity'))
        url = 'https://kalshi.com/markets/' + str(row.get('ticker') or '')
        close_time = row.get('close_time') or row.get('expiration_time')
    elif source == 'metaculus':
        title = row.get('title') or row.get('question') or row.get('short_title')
        if not title:
            return None
        agg = row.get('possibilities') or row.get('community_prediction') or row.get('prediction') or {}
        probability = None
        if isinstance(agg, dict):
            probability = probability_from_values(agg.get('prediction'), agg.get('full'), agg.get('q2'))
        else:
            probability = probability_from_values(agg)
        volume = as_float(row.get('number_of_predictions') or row.get('activity') or row.get('num_predictions'))
        url = 'https://www.metaculus.com/questions/' + str(row.get('id') or '')
        close_time = row.get('scheduled_close_time') or row.get('close_time')
    else:
        return None

    theme, all_themes = theme_for(str(title))
    quality = signal_quality(str(title), theme)
    prob_24h = probability_from_values(row.get('probability_24h_ago'), row.get('oneDayPriceChange'))
    return {
        'source': source,
        'title': str(title),
        'url': url,
        'probability': probability,
        'probability_24h_reference': prob_24h,
        'probability_delta_24h': round(probability - prob_24h, 4) if probability is not None and prob_24h is not None else None,
        'volume_or_liquidity': volume,
        'close_time': close_time,
        'theme': theme,
        'matched_themes': all_themes,
        'affected_channels': THEME_CHANNELS.get(theme, []),
        'signal_quality': quality,
        'raw_keys': sorted(row.keys())[:40],
        'policy': 'read_only_event_probability_proxy_no_betting_no_trading_authority',
    }


def source_urls(limit: int) -> dict[str, str]:
    return {
        'polymarket': 'https://gamma-api.polymarket.com/markets?' + urllib.parse.urlencode({'active': 'true', 'closed': 'false', 'limit': str(limit), 'order': 'volume24hr', 'ascending': 'false'}),
        'kalshi': 'https://api.elections.kalshi.com/trade-api/v2/markets?' + urllib.parse.urlencode({'limit': str(limit), 'status': 'open'}),
        'metaculus': 'https://www.metaculus.com/api2/questions/?' + urllib.parse.urlencode({'limit': str(limit), 'order_by': '-activity'}),
    }


def fetch_source(source: str, url: str, timeout: int) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    data = fetch_json(url, timeout=timeout)
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        rows = data.get('markets') or data.get('results') or data.get('questions') or data.get('data') or []
    else:
        rows = []
    if isinstance(rows, dict):
        rows = rows.get('markets') or rows.get('results') or []
    normalized = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        item = normalize_market(source, row)
        if item:
            normalized.append(item)
    return normalized, None


def main() -> None:
    parser = argparse.ArgumentParser(description='Collect read-only prediction market probability signals for paper research')
    parser.add_argument('--output', default=str(OUT))
    parser.add_argument('--limit', type=int, default=60)
    parser.add_argument('--timeout', type=int, default=12)
    parser.add_argument('--sources', default='polymarket,kalshi,metaculus')
    parser.add_argument('--no-fetch', action='store_true', help='Emit policy/schema packet without network fetch')
    args = parser.parse_args()

    items: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    urls = source_urls(max(1, min(args.limit, 200)))
    selected = [s.strip() for s in args.sources.split(',') if s.strip()]
    if not args.no_fetch:
        for source in selected:
            url = urls.get(source)
            if not url:
                errors.append({'source': source, 'error': 'unknown_source'})
                continue
            try:
                rows, err = fetch_source(source, url, args.timeout)
                items.extend(rows)
                if err:
                    errors.append(err)
            except Exception as exc:
                errors.append({'source': source, 'error': type(exc).__name__, 'message': str(exc)[:240]})
    for item in items:
        item['signal_score'] = round(signal_rank(item)[0], 4)
    items = sorted(items, key=signal_rank, reverse=True)[:args.limit]
    theme_counts = {theme: sum(1 for row in items if row.get('theme') == theme) for theme in sorted({row.get('theme') for row in items})}
    actionable = [row for row in items if row.get('theme') != 'uncategorized_event' and row.get('probability') is not None and row.get('signal_quality') == 'thematic_event_probability']
    status = 'ok' if items else ('degraded' if errors else 'empty')
    packet = {
        'run_at': utc_now(),
        'mode': 'prediction_market_signal_v1',
        'real_trading': False,
        'betting_enabled': False,
        'order_authority': False,
        'policy': {
            'purpose': 'Read public prediction-market/event-probability signals as research-only alternative data.',
            'allowed_use': 'Advisory event probability proxy for paper research and later outcome attribution.',
            'disallowed_use': 'No betting, no sportsbook account use, no real orders, no direct recommendation approval.',
            'interpretation': 'Use probability level, delta, liquidity, and cross-source agreement as weak context only.',
        },
        'sources_requested': selected,
        'source_urls': {k: urls.get(k) for k in selected if k in urls},
        'items': items,
        'summary': {
            'status': status,
            'item_count': len(items),
            'actionable_event_count': len(actionable),
            'theme_counts': theme_counts,
            'error_count': len(errors),
            'top_events': [{'source': x.get('source'), 'title': x.get('title'), 'probability': x.get('probability'), 'delta_24h': x.get('probability_delta_24h'), 'theme': x.get('theme'), 'signal_score': x.get('signal_score')} for x in actionable[:8]],
        },
        'errors': errors,
    }
    warnings = [f"{e.get('source')}: {e.get('error')}" for e in errors]
    attach_contract(packet, 'prediction_market_signal_agent', status=status, outputs={'item_count': len(items), 'error_count': len(errors)}, metrics=packet['summary'], warnings=warnings[:10], next_actions=['Backtest event probability deltas against related ETF/symbol 1D/5D/20D outcomes before using as score context.'])
    write_json_and_static(Path(args.output), packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
