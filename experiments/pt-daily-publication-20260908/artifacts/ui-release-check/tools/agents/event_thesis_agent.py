#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import read_json, write_json

OUT = Path("/tmp/event_thesis_latest.json")

EVENT_RULES = [
    {
        "event_type": "war_escalation",
        "keywords": ["war", "invasion", "missile", "attack", "conflict", "ukraine", "russia", "iran", "israel", "전쟁", "침공", "공격", "미사일", "분쟁", "우크라이나", "러시아", "이란", "이스라엘"],
        "affected_channels": ["defense", "energy", "shipping", "safe_haven", "inflation"],
        "beneficiaries": ["defense", "energy", "shipping", "gold", "usd"],
        "victims": ["airlines", "chemicals", "transport_cost_sensitive", "high_beta_growth"],
        "safe_havens": ["gold", "usd", "cash", "low_vol_quality"],
        "aggressive_interpretation": "전쟁/지정학 리스크는 방산과 원자재/운송 병목 수혜를 단기 전술 후보로 만든다.",
        "conservative_interpretation": "전쟁은 지수 변동성과 tail risk를 키우므로 신규 매수 축소, 금/달러/현금성 대기 논리가 강하다.",
        "decay_days": 20,
    },
    {
        "event_type": "middle_east_oil_shock",
        "keywords": ["iran", "israel", "middle east", "opec", "oil", "crude", "wti", "brent", "hormuz", "이란", "이스라엘", "중동", "원유", "유가", "호르무즈"],
        "affected_channels": ["oil", "refining", "shipping", "inflation", "airline_cost"],
        "beneficiaries": ["energy", "refining", "shipping", "defense", "gold"],
        "victims": ["airlines", "chemicals", "transport", "consumer_discretionary"],
        "safe_havens": ["gold", "usd", "cash"],
        "aggressive_interpretation": "중동/유가 충격은 에너지/정유/해운/방산에 전술적 upside를 줄 수 있다.",
        "conservative_interpretation": "유가 충격은 인플레와 비용 부담을 키워 시장 beta를 낮추고 hedge 우선 판단을 만든다.",
        "decay_days": 15,
    },
    {
        "event_type": "black_sea_grain_shock",
        "keywords": ["grain", "wheat", "corn", "food price", "black sea", "ukraine", "곡물", "밀", "옥수수", "식량", "흑해", "우크라이나"],
        "affected_channels": ["grain", "food", "fertilizer", "inflation"],
        "beneficiaries": ["food", "fertilizer", "agriculture_equipment", "grain_trading"],
        "victims": ["food_cost_sensitive", "consumer_margin"],
        "safe_havens": ["cash", "low_vol_quality"],
        "aggressive_interpretation": "곡물 공급 충격은 음식료/비료/농업 관련 종목의 전술 수혜 thesis가 된다.",
        "conservative_interpretation": "식량 가격 충격은 비용 인플레라 확산 범위가 넓으면 방어적 배분이 우선이다.",
        "decay_days": 30,
    },
    {
        "event_type": "rate_cut_liquidity",
        "keywords": ["rate cut", "fed cut", "bond yield fall", "금리 인하", "금리하락", "유동성", "채권금리 하락"],
        "affected_channels": ["liquidity", "growth_duration", "brokerage", "real_estate"],
        "beneficiaries": ["growth", "semiconductor", "brokerage", "bio", "real_estate"],
        "victims": ["banks_net_interest_margin"],
        "safe_havens": ["bonds", "quality_growth"],
        "aggressive_interpretation": "금리 하락/유동성 완화는 성장주/증권/바이오 같은 duration 자산에 우호적이다.",
        "conservative_interpretation": "금리 인하 기대가 경기 둔화를 반영하는 경우 실적 방어력이 더 중요하다.",
        "decay_days": 25,
    },
    {
        "event_type": "krw_weakness_export",
        "keywords": ["won weak", "usdkrw", "fx", "원화 약세", "환율", "달러원"],
        "affected_channels": ["fx", "exporters", "import_cost", "foreign_flow"],
        "beneficiaries": ["exporters", "semiconductor", "shipbuilding", "auto"],
        "victims": ["import_cost_sensitive", "airlines", "retail_margin"],
        "safe_havens": ["usd", "cash"],
        "aggressive_interpretation": "원화 약세는 수출주 이익 기대를 높일 수 있어 반도체/조선/자동차를 점검한다.",
        "conservative_interpretation": "급격한 환율 상승은 외국인 수급과 비용 부담 리스크라 포지션 축소 근거가 된다.",
        "decay_days": 20,
    },
]

CHANNEL_ALIASES = {
    "defense": ["방산", "defense", "aerospace", "missile", "한화에어로", "lig", "풍산"],
    "energy": ["energy", "oil", "gas", "정유", "에너지", "석유", "가스"],
    "refining": ["refining", "정유", "s-oil", "sk이노베이션", "gs"],
    "shipping": ["shipping", "shipbuilding", "해운", "조선", "중공업"],
    "gold": ["gold", "금", "safe haven"],
    "food": ["food", "음식료", "식품", "곡물"],
    "fertilizer": ["fertilizer", "비료", "농업"],
    "semiconductor": ["semiconductor", "반도체", "전자", "ai"],
    "brokerage": ["brokerage", "증권", "금융"],
    "bio": ["bio", "바이오", "제약"],
    "shipbuilding": ["shipbuilding", "조선", "중공업"],
    "auto": ["auto", "자동차"],
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def text_of_issue(issue: dict) -> str:
    parts = [issue.get("label"), issue.get("theme_hint"), issue.get("narrative")]
    for src in issue.get("narrative_sources") or []:
        parts.append(src.get("title"))
    for member in issue.get("members") or []:
        parts.append(member.get("name"))
        parts.append(member.get("symbol"))
    return " ".join(str(x or "") for x in parts).lower()


def score_rule(text: str, rule: dict) -> int:
    return sum(1 for kw in rule["keywords"] if kw.lower() in text)


def channel_hits(text: str, channels: list[str]) -> list[str]:
    hits = []
    for channel in channels:
        aliases = CHANNEL_ALIASES.get(channel, [channel])
        if any(alias.lower() in text for alias in aliases):
            hits.append(channel)
    return hits


def build_thesis(issue: dict, source: str) -> list[dict]:
    text = text_of_issue(issue)
    out = []
    for rule in EVENT_RULES:
        matched = score_rule(text, rule)
        if matched <= 0:
            continue
        if rule["event_type"] == "black_sea_grain_shock" and (matched < 2 or not any(k in text for k in ["grain", "wheat", "corn", "food price", "black sea", "곡물", "밀", "옥수수", "식량", "흑해"] )):
            continue
        if rule["event_type"] == "middle_east_oil_shock" and not any(k in text for k in ["oil", "crude", "wti", "brent", "hormuz", "opec", "원유", "유가", "호르무즈", "중동", "iran", "israel", "이란", "이스라엘"]):
            continue
        explicit_channels = channel_hits(text, rule.get("affected_channels") or [])
        confidence = min(0.92, 0.42 + matched * 0.12 + (issue.get("confidence") or 0) * 0.18 + (0.08 if explicit_channels else 0))
        impact = max(float(issue.get("impact_score") or 0), min(100.0, confidence * 100))
        out.append({
            "event_type": rule["event_type"],
            "source_issue_id": issue.get("issue_id"),
            "source": source,
            "label": issue.get("label") or issue.get("theme_hint") or rule["event_type"],
            "market": issue.get("market"),
            "confidence": round(confidence, 3),
            "impact_score": round(impact, 2),
            "matched_keyword_count": matched,
            "matched_channels_in_issue": explicit_channels,
            "affected_channels": rule["affected_channels"],
            "beneficiaries": rule["beneficiaries"],
            "victims": rule["victims"],
            "safe_havens": rule["safe_havens"],
            "decay_days": rule["decay_days"],
            "aggressive_interpretation": rule["aggressive_interpretation"],
            "conservative_interpretation": rule["conservative_interpretation"],
            "evidence": {
                "narrative": issue.get("narrative"),
                "top_source_titles": [s.get("title") for s in (issue.get("narrative_sources") or [])[:3]],
                "members": [{"symbol": m.get("symbol"), "name": m.get("name")} for m in (issue.get("members") or [])[:8]],
            },
            "policy": "event thesis is advisory context; committee members interpret it differently by mandate",
        })
    return out



def build_prediction_market_thesis(item: dict) -> list[dict]:
    theme = item.get("theme") or "uncategorized_event"
    if theme == "uncategorized_event" or item.get("signal_quality") == "low_signal_sports_or_novelty":
        return []
    probability = item.get("probability")
    delta = item.get("probability_delta_24h")
    liquidity = item.get("volume_or_liquidity") or 0
    confidence = 0.35
    if probability is not None:
        confidence += min(0.25, abs(float(probability) - 0.5) * 0.5)
    if delta is not None:
        confidence += min(0.18, abs(float(delta)) * 1.8)
    if liquidity:
        confidence += min(0.12, float(liquidity) / 1_000_000 * 0.03)
    confidence = round(min(0.82, confidence), 3)
    if confidence < 0.42:
        return []
    return [{
        "event_type": f"prediction_market_{theme}",
        "source_issue_id": item.get("url") or item.get("title"),
        "source": "prediction_market_signal",
        "label": item.get("title") or theme,
        "market": None,
        "confidence": confidence,
        "impact_score": round(confidence * 100, 2),
        "probability": probability,
        "probability_delta_24h": delta,
        "volume_or_liquidity": liquidity,
        "affected_channels": item.get("affected_channels") or [],
        "beneficiaries": item.get("affected_channels") or [],
        "victims": [],
        "safe_havens": ["cash"] if theme in {"geopolitical_risk", "oil_energy"} else [],
        "decay_days": 7 if delta is not None and abs(float(delta or 0)) >= 0.05 else 14,
        "aggressive_interpretation": "예측시장 확률/거래 신호가 관련 테마의 단기 paper research 우선순위를 높입니다.",
        "conservative_interpretation": "예측시장 신호는 조작/편향/마진 가능성이 있어 가격·뉴스·수급 확인 전에는 advisory context로만 둡니다.",
        "evidence": {
            "source": item.get("source"),
            "url": item.get("url"),
            "probability": probability,
            "probability_delta_24h": delta,
            "policy": item.get("policy"),
        },
        "policy": "prediction market signal is advisory, read-only, paper-only; no betting or direct trade authority",
    }]

def dedupe(theses: list[dict]) -> list[dict]:
    best = {}
    for thesis in theses:
        key = (thesis.get("event_type"), thesis.get("market"), thesis.get("source_issue_id") or thesis.get("label"))
        current = best.get(key)
        if not current or (thesis.get("impact_score") or 0) > (current.get("impact_score") or 0):
            best[key] = thesis
    return sorted(best.values(), key=lambda x: (x.get("impact_score") or 0, x.get("confidence") or 0), reverse=True)


def main() -> None:
    packets = [
        ("market_issue_narrative", read_json("/tmp/market_issue_narrative_latest.json", {"issues": []})),
        ("market_news_issue_scout", read_json("/tmp/market_news_issue_scout_latest.json", {"issues": []})),
        ("market_issue_scout", read_json("/tmp/market_issue_scout_latest.json", {"issues": []})),
    ]
    prediction_packet = read_json("/tmp/prediction_market_signal_latest.json", {"items": []})
    theses = []
    for source, packet in packets:
        for issue in packet.get("issues") or packet.get("items") or []:
            theses.extend(build_thesis(issue, source))
    for item in prediction_packet.get("items") or []:
        theses.extend(build_prediction_market_thesis(item))
    active = [t for t in dedupe(theses) if (t.get("confidence") or 0) >= 0.48]
    packet = {
        "run_at": utc_now(),
        "mode": "event_thesis_v1",
        "real_trading": False,
        "theses": active,
        "summary": {
            "thesis_count": len(active),
            "event_type_counts": {k: sum(1 for t in active if t.get("event_type") == k) for k in sorted({t.get("event_type") for t in active})},
            "top_theses": [{"event_type": t.get("event_type"), "label": t.get("label"), "impact_score": t.get("impact_score"), "confidence": t.get("confidence")} for t in active[:5]],
            "prediction_market_signal_count": len(prediction_packet.get("items") or []),
        },
    }
    attach_contract(packet, "event_thesis_agent", status="ok", outputs={"thesis_count": len(active)}, metrics={"thesis_count": len(active)}, warnings=[], next_actions=[])
    write_json(OUT, packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
