#!/usr/bin/env python3
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path('/service/services/paper_trader')
CANDIDATES = [
    ROOT / 'state/latest/recommendation_aftermarket_review_last_ready.json',
    ROOT / 'state/latest/recommendation_aftermarket_review_latest.json',
    ROOT / 'static/recommendation_aftermarket_review_last_ready.json',
    ROOT / 'static/recommendation_aftermarket_review_latest.json',
    Path('/tmp/recommendation_aftermarket_review_last_ready.json'),
    Path('/tmp/recommendation_aftermarket_review_latest.json'),
]
MARKER_DIR = ROOT / 'state/notifications'

def load(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        return None

def main() -> None:
    today = datetime.now(ZoneInfo('Asia/Seoul')).date().isoformat()
    marker = MARKER_DIR / f'aftermarket_review_sent_{today}.json'
    if marker.exists():
        print('NO_REPLY')
        return
    picked = None
    source = None
    for path in CANDIDATES:
        packet = load(path)
        if not packet:
            continue
        if packet.get('ready') is True and str(packet.get('evaluation_date') or '')[:10] == today:
            picked = packet
            source = str(path)
            break
    if not picked:
        print('NO_REPLY')
        return
    summary = picked.get('summary') or {}
    rec = summary.get('recommendation_performance') or {}
    org = summary.get('organization_efficiency') or {}
    lines = [
        f"장마감 리뷰 완료 ({picked.get('evaluation_date')} KST)",
        f"추천 성과: 완료 {rec.get('complete_count', 0)} / 추적중 {rec.get('pending_count', 0)} / 목표도달 {rec.get('event_counts', {}).get('target_hit', 0)} / 손절 {rec.get('event_counts', {}).get('stop_hit', 0)}",
        f"수익률: target hit {rec.get('target_hit_rate_pct')}% / 평균 {rec.get('avg_return_pct')}% / 벤치 대비 {rec.get('avg_excess_pct')}%",
        f"약한 후보 {rec.get('weak_completed_count', 0)} / 강한 후보 {rec.get('strong_completed_count', 0)}",
    ]
    if org:
        lines.append(f"조직 판단: 유지 {org.get('keep', 0)} / 저빈도 {org.get('low_frequency', 0)} / 기본 off {org.get('default_off', 0)}")
    proposals = picked.get('proposals') or []
    if proposals:
        lines.append('제안:')
        for proposal in proposals[:3]:
            title = proposal.get('title') or 'proposal'
            reason = proposal.get('reason') or ''
            lines.append(f"- {title}: {reason}")
    lines.append('실거래/주문 없음. paper-only 리뷰야.')
    MARKER_DIR.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps({'sent_at': datetime.now(ZoneInfo('Asia/Seoul')).isoformat(), 'source': source, 'evaluation_date': today}, ensure_ascii=False, indent=2), encoding='utf-8')
    print('\n'.join(lines)[:3900])

if __name__ == '__main__':
    main()
