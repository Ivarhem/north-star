#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.kis_client import KisClient, first_output, kis_code, num, pick, utc_now
from tools.agents.lib.runtime import read_json, write_json_and_static

KST = ZoneInfo('Asia/Seoul')
PRICE_PATH = '/uapi/domestic-stock/v1/quotations/inquire-price'
PRICE_TR = 'FHKST01010100'
DEFAULT_STATE_DIR = ROOT / 'state' / 'intraday_recommendation_quotes'
DEFAULT_OUTPUT = '/tmp/recommendation_intraday_monitor_latest.json'


def is_kr(symbol: str) -> bool:
    return str(symbol or '').upper().endswith(('.KS', '.KQ'))


def kst_now() -> datetime:
    return datetime.now(KST)


def load_recommendations(limit: int) -> list[dict]:
    data = read_json('/tmp/recommendations_latest.json')
    out = []
    for item in data.get('items') or []:
        symbol = str(item.get('symbol') or '').upper()
        if not is_kr(symbol):
            continue
        out.append({
            'symbol': symbol,
            'code': kis_code(symbol),
            'name': item.get('name'),
            'score': item.get('score'),
            'bucket': item.get('recommendation_bucket') or item.get('bucket'),
            'trade_eligible': bool(item.get('trade_eligible')),
            'target_1': item.get('target_1'),
            'target_2': item.get('target_2'),
            'target_3': item.get('target_3'),
            'stop_reference': item.get('stop_reference'),
            'source_run_at': data.get('run_at'),
        })
        if len(out) >= limit:
            break
    return out


def quote(client: KisClient, rec: dict) -> dict:
    payload = client.get(
        os.getenv('KIS_PRICE_PATH', PRICE_PATH),
        os.getenv('KIS_TR_ID_PRICE', PRICE_TR),
        {'FID_COND_MRKT_DIV_CODE': 'J', 'FID_INPUT_ISCD': rec['code']},
        timeout=8,
    )
    row = first_output(payload)
    price = num(pick(row, 'stck_prpr', 'prpr', 'last', 'price'))
    prev_close = num(pick(row, 'stck_sdpr', 'stck_clpr', 'clpr', 'regular_close'))
    open_price = num(pick(row, 'stck_oprc', 'oprc'))
    high = num(pick(row, 'stck_hgpr', 'hgpr'))
    low = num(pick(row, 'stck_lwpr', 'lwpr'))
    volume = num(pick(row, 'acml_vol'))
    trading_value = num(pick(row, 'acml_tr_pbmn'))
    change_pct = num(pick(row, 'prdy_ctrt'))
    return {
        'ts': utc_now(),
        'ts_kst': kst_now().isoformat(),
        'symbol': rec['symbol'],
        'code': rec['code'],
        'name': rec.get('name'),
        'price': price,
        'prev_close': prev_close,
        'open': open_price,
        'high': high,
        'low': low,
        'volume': volume,
        'trading_value': trading_value,
        'change_pct': change_pct,
        'score': rec.get('score'),
        'bucket': rec.get('bucket'),
        'trade_eligible': rec.get('trade_eligible'),
        'target_1': rec.get('target_1'),
        'target_2': rec.get('target_2'),
        'target_3': rec.get('target_3'),
        'stop_reference': rec.get('stop_reference'),
        'source_run_at': rec.get('source_run_at'),
    }


def append_rows(state_dir: Path, rows: list[dict]) -> Path:
    state_dir.mkdir(parents=True, exist_ok=True)
    path = state_dir / f'{kst_now().date().isoformat()}.jsonl'
    with path.open('a', encoding='utf-8') as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n')
    return path


def rotate_state(state_dir: Path, keep_days: int) -> list[str]:
    if keep_days <= 0 or not state_dir.exists():
        return []
    cutoff = kst_now().date() - timedelta(days=keep_days - 1)
    removed = []
    for path in state_dir.glob('*.jsonl'):
        try:
            day = datetime.strptime(path.stem, '%Y-%m-%d').date()
        except ValueError:
            continue
        if day < cutoff:
            path.unlink(missing_ok=True)
            removed.append(str(path))
    return removed


def load_recent_rows(state_dir: Path, keep_days: int, max_rows: int) -> list[dict]:
    if not state_dir.exists():
        return []
    cutoff = kst_now().date() - timedelta(days=max(1, keep_days) - 1)
    rows = []
    for path in sorted(state_dir.glob('*.jsonl')):
        try:
            day = datetime.strptime(path.stem, '%Y-%m-%d').date()
        except ValueError:
            continue
        if day < cutoff:
            continue
        for line in path.read_text(encoding='utf-8').splitlines():
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    return rows[-max_rows:]


def pct(a, b):
    return round((float(a) / float(b) - 1.0) * 100.0, 2) if a not in (None, 0) and b not in (None, 0) else None


def summarize(rows: list[dict]) -> dict:
    by_symbol = defaultdict(list)
    for row in rows:
        if row.get('symbol'):
            by_symbol[row['symbol']].append(row)
    items = []
    for symbol, xs in sorted(by_symbol.items()):
        xs = sorted(xs, key=lambda x: x.get('ts') or '')
        prices = [float(x['price']) for x in xs if x.get('price')]
        if not prices:
            continue
        first = prices[0]
        last = prices[-1]
        low = min(prices)
        high = max(prices)
        latest = xs[-1]
        target_1 = latest.get('target_1')
        stop = latest.get('stop_reference')
        target_gap = round((float(target_1) / last - 1.0) * 100.0, 2) if target_1 and last else None
        stop_gap = round((last / float(stop) - 1.0) * 100.0, 2) if stop and last else None
        items.append({
            'symbol': symbol,
            'code': latest.get('code'),
            'name': latest.get('name'),
            'sample_count': len(xs),
            'first_price': first,
            'last_price': last,
            'low_price': low,
            'high_price': high,
            'return_since_first_pct': pct(last, first),
            'rebound_from_low_pct': pct(last, low),
            'fade_from_high_pct': pct(last, high),
            'target_1': target_1,
            'target_gap_pct': target_gap,
            'stop_reference': stop,
            'stop_buffer_pct': stop_gap,
            'latest_change_pct': latest.get('change_pct'),
            'latest_volume': latest.get('volume'),
            'trade_eligible': latest.get('trade_eligible'),
            'bucket': latest.get('bucket'),
            'decision_hint': decision_hint(target_gap, stop_gap, pct(last, low), pct(last, high)),
        })
    leaders = sorted(items, key=lambda x: (x.get('return_since_first_pct') is not None, x.get('return_since_first_pct') or -999), reverse=True)[:5]
    weak = sorted(items, key=lambda x: x.get('return_since_first_pct') if x.get('return_since_first_pct') is not None else 999)[:5]
    return {'symbol_count': len(items), 'items': items, 'leaders': leaders, 'weak': weak}


def decision_hint(target_gap, stop_gap, rebound, fade):
    if stop_gap is not None and stop_gap <= 2.0:
        return 'near_stop_watch'
    if target_gap is not None and target_gap <= 1.5:
        return 'near_target_scaleout_watch'
    if rebound is not None and rebound >= 2.0 and (fade is None or fade > -2.0):
        return 'dip_rebound_strength'
    if fade is not None and fade <= -3.0:
        return 'intraday_fade_watch'
    return 'track'


def main() -> None:
    ap = argparse.ArgumentParser(description='Read-only minute-level recommendation quote monitor with 7-day rolling storage')
    ap.add_argument('--state-dir', default=str(DEFAULT_STATE_DIR))
    ap.add_argument('--output', default=DEFAULT_OUTPUT)
    ap.add_argument('--limit', type=int, default=20)
    ap.add_argument('--keep-days', type=int, default=7)
    ap.add_argument('--max-summary-rows', type=int, default=20000)
    ap.add_argument('--no-fetch', action='store_true', help='Analyze stored rows without calling KIS')
    args = ap.parse_args()

    state_dir = Path(args.state_dir)
    removed = rotate_state(state_dir, args.keep_days)
    recs = load_recommendations(args.limit)
    fetched = []
    errors = []
    if not args.no_fetch and recs:
        client = KisClient()
        if not client.settings.configured:
            errors.append({'scope': 'kis', 'error': client.disabled_packet().get('reason')})
        else:
            for rec in recs:
                try:
                    fetched.append(quote(client, rec))
                except Exception as exc:
                    errors.append({'symbol': rec.get('symbol'), 'error': type(exc).__name__, 'message': str(exc)[:240]})
            if fetched:
                append_rows(state_dir, fetched)
    recent_rows = load_recent_rows(state_dir, args.keep_days, args.max_summary_rows)
    trend = summarize(recent_rows)
    packet = {
        'run_at': utc_now(),
        'mode': 'recommendation_intraday_monitor',
        'real_trading': False,
        'authority': 'read_only_recommendation_quote_monitor_no_orders',
        'storage_policy': {'state_dir': str(state_dir), 'keep_days': args.keep_days, 'format': 'daily_jsonl_rotated'},
        'recommendation_count': len(recs),
        'fetched_count': len(fetched),
        'error_count': len(errors),
        'removed_files': removed,
        'trend': trend,
        'summary': {
            'recommendation_count': len(recs),
            'fetched_count': len(fetched),
            'tracked_symbol_count': trend.get('symbol_count'),
            'leaders': [x.get('symbol') for x in trend.get('leaders', [])[:5]],
            'weak': [x.get('symbol') for x in trend.get('weak', [])[:5]],
        },
        'errors': errors,
        'warnings': ['minute quotes are research/strategy evidence only; no order authority'],
        'next_actions': ['Use trend.decision_hint for entry timing, scale-out watch, and weak/fade review; keep fund/risk gates separate.'],
    }
    attach_contract(packet, 'recommendation_intraday_monitor_agent', status='degraded' if errors else 'ok', inputs={'recommendation_count': len(recs), 'keep_days': args.keep_days}, outputs={'fetched_count': len(fetched), 'tracked_symbol_count': trend.get('symbol_count')}, metrics=packet['summary'], warnings=packet['warnings'] + [e.get('message') or e.get('error') for e in errors[:3]], next_actions=packet['next_actions'])
    write_json_and_static(args.output, packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
