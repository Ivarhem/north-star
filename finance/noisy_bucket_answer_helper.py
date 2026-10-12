#!/usr/bin/env python3
"""Parse the four-bucket visibility pass without touching raw finance rows."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass


ORDERED_BUCKETS = ("coupang", "google_play", "internet_commerce", "gs25")
BUCKET_LABELS = {
    "coupang": ("쿠팡(쿠페이)", "쿠팡", "쿠페이", "coupang", "coupang pay"),
    "google_play": ("Google Play", "google play", "구글플레이", "구글 플레이", "구글"),
    "internet_commerce": ("인터넷상거래", "internet commerce", "online commerce"),
    "gs25": ("GS25", "gs25", "gs", "지에스25", "지에스"),
}
DISPLAY_NAMES = {
    "coupang": "쿠팡(쿠페이)",
    "google_play": "Google Play",
    "internet_commerce": "인터넷상거래",
    "gs25": "GS25",
}


@dataclass(frozen=True)
class Decision:
    bucket: str
    decision: str
    note: str


def _tokens(raw: str) -> list[str]:
    raw = raw.strip()
    if "=" in raw and not re.search(r"[:：]", raw) and _has_bucket_order_header(raw):
        raw = raw.split("=", 1)[1]
    parts = re.split(r"[,，、/\n;；|]+", raw.lower())
    return [re.sub(r"\s+", " ", part).strip() for part in parts if part.strip()]


def _has_bucket_order_header(raw: str) -> bool:
    left = raw.split("=", 1)[0].lower()
    matches = sum(
        any(re.search(rf"\b{re.escape(label.lower())}\b", left) for label in labels)
        for labels in BUCKET_LABELS.values()
    )
    return matches >= 2


def _strip_label(answer: str, labels: tuple[str, ...]) -> str:
    for label in labels:
        pattern = rf"^{re.escape(label.lower())}(?:은요?|는요?)?\s*(?:[:：=-]|\s+)\s*(.+)$"
        match = re.match(pattern, answer)
        if match:
            return match.group(1).strip()
    return answer


def _labeled_answers(raw: str) -> dict[str, str]:
    answers: dict[str, str] = {}
    for segment in _tokens(raw):
        segment = re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", segment).strip()
        for bucket in ORDERED_BUCKETS:
            value = _strip_label(segment, BUCKET_LABELS[bucket])
            if value != segment:
                if bucket in answers:
                    raise ValueError(f"duplicate answer for {DISPLAY_NAMES[bucket]}: {segment!r}")
                answers[bucket] = value
                break
    return answers


def _ordered_answers(raw: str) -> list[tuple[str, str]]:
    labeled = _labeled_answers(raw)
    if labeled:
        return [(bucket, labeled[bucket]) for bucket in ORDERED_BUCKETS if bucket in labeled]
    return list(zip(ORDERED_BUCKETS, _tokens(raw)))


def _normalize(answer: str, bucket: str) -> Decision:
    aliases = {
        "intentional": "one-off-intentional",
        "one-off-intentional": "one-off-intentional",
        "one off": "one-off-intentional",
        "one-off": "one-off-intentional",
        "intentional purchase": "one-off-intentional",
        "planned purchase": "one-off-intentional",
        "intended": "one-off-intentional",
        "planned": "one-off-intentional",
        "needed": "one-off-intentional",
        "household": "one-off-intentional",
        "household goods": "one-off-intentional",
        "groceries": "one-off-intentional",
        "supplies": "one-off-intentional",
        "shopping": "one-off-intentional",
        "online shopping": "one-off-intentional",
        "keep": "one-off-intentional",
        "ok": "one-off-intentional",
        "okay": "one-off-intentional",
        "의도": "one-off-intentional",
        "의도한": "one-off-intentional",
        "의도적": "one-off-intentional",
        "괜찮아": "one-off-intentional",
        "괜찮음": "one-off-intentional",
        "오케이": "one-off-intentional",
        "유지": "one-off-intentional",
        "킵": "one-off-intentional",
        "일회성": "one-off-intentional",
        "일회성 구매": "one-off-intentional",
        "일회 구매": "one-off-intentional",
        "일회": "one-off-intentional",
        "단발": "one-off-intentional",
        "구매": "one-off-intentional",
        "산거": "one-off-intentional",
        "산 거": "one-off-intentional",
        "필요한거": "one-off-intentional",
        "필요한 것": "one-off-intentional",
        "필요한 거": "one-off-intentional",
        "필요": "one-off-intentional",
        "필요함": "one-off-intentional",
        "필요한": "one-off-intentional",
        "필요했던거": "one-off-intentional",
        "필요했던 거": "one-off-intentional",
        "장보기": "one-off-intentional",
        "장": "one-off-intentional",
        "장본거": "one-off-intentional",
        "장본 거": "one-off-intentional",
        "생활용품": "one-off-intentional",
        "생활용": "one-off-intentional",
        "집안용품": "one-off-intentional",
        "소모품": "one-off-intentional",
        "생필품": "one-off-intentional",
        "생활비": "one-off-intentional",
        "식비": "one-off-intentional",
        "식재료": "one-off-intentional",
        "먹을거": "one-off-intentional",
        "먹을 것": "one-off-intentional",
        "먹을 거": "one-off-intentional",
        "마트": "one-off-intentional",
        "쇼핑": "one-off-intentional",
        "온라인쇼핑": "one-off-intentional",
        "온라인 쇼핑": "one-off-intentional",
        "배송": "one-off-intentional",
        "택배": "one-off-intentional",
        "로켓배송": "one-off-intentional",
        "로켓 배송": "one-off-intentional",
        "쿠팡주문": "one-off-intentional",
        "쿠팡 주문": "one-off-intentional",
        "주문": "one-off-intentional",
        "주문건": "one-off-intentional",
        "주문한거": "one-off-intentional",
        "주문한 거": "one-off-intentional",
        "subscription": "subscription",
        "sub": "subscription",
        "membership": "subscription",
        "recurring payment": "subscription",
        "monthly": "subscription",
        "app purchase": "subscription",
        "in-app purchase": "subscription",
        "구독": "subscription",
        "구독결제": "subscription",
        "구독 결제": "subscription",
        "정기구독": "subscription",
        "월정액": "subscription",
        "매달": "subscription",
        "멤버십": "subscription",
        "회원권": "subscription",
        "정기": "subscription",
        "정기결제": "subscription",
        "정기 결제": "subscription",
        "자동결제": "subscription",
        "자동 결제": "subscription",
        "앱결제": "subscription",
        "앱 결제": "subscription",
        "앱구매": "subscription",
        "앱 구매": "subscription",
        "게임결제": "subscription",
        "게임 결제": "subscription",
        "인앱결제": "subscription",
        "인앱 결제": "subscription",
        "인앱구매": "subscription",
        "인앱 구매": "subscription",
        "habit": "recurring habit",
        "recurring habit": "recurring habit",
        "routine": "recurring habit",
        "snack": "recurring habit",
        "snacks": "recurring habit",
        "convenience": "recurring habit",
        "습관": "recurring habit",
        "습관성": "recurring habit",
        "반복습관": "recurring habit",
        "반복": "recurring habit",
        "간식": "recurring habit",
        "간식비": "recurring habit",
        "편의점": "recurring habit",
        "편의점습관": "recurring habit",
        "야식": "recurring habit",
        "자주": "recurring habit",
        "커피": "recurring habit",
        "군것질": "recurring habit",
        "음료": "recurring habit",
        "음료수": "recurring habit",
        "맥주": "recurring habit",
        "담배": "recurring habit",
        "investigate": "investigate",
        "check": "investigate",
        "review": "investigate",
        "unsure": "investigate",
        "not sure": "investigate",
        "unknown": "investigate",
        "skip": "investigate",
        "pass": "investigate",
        "later": "investigate",
        "확인": "investigate",
        "확인 필요": "investigate",
        "검토": "investigate",
        "조사": "investigate",
        "모름": "investigate",
        "몰라": "investigate",
        "모르겠음": "investigate",
        "모르겠어": "investigate",
        "애매": "investigate",
        "애매함": "investigate",
        "헷갈림": "investigate",
        "불확실": "investigate",
        "불명": "investigate",
        "기억안남": "investigate",
        "기억 안 남": "investigate",
        "보류": "investigate",
        "패스": "investigate",
        "나중에": "investigate",
        "확인필요": "investigate",
        "확인해볼게": "investigate",
        "봐야함": "investigate",
        "잘모름": "investigate",
        "잘 모름": "investigate",
        "잘 모르겠음": "investigate",
    }
    cleaned = _strip_label(answer, BUCKET_LABELS[bucket])
    cleaned = re.sub(
        r"\s*(?:입니다|이에요|예요|이네요|네요|이고요|이고|이요|이야|야|임|(?<!필)요)$",
        "",
        cleaned,
    ).strip()
    cleaned = re.sub(r"^(?:그냥|대부분|거의|아마|일단|mostly|probably)\s+", "", cleaned).strip()
    if cleaned not in aliases:
        raise ValueError(f"unsupported {DISPLAY_NAMES[bucket]} answer: {answer!r}")
    decision = aliases[cleaned]
    notes = {
        "one-off-intentional": "intentional purchases; do not count as leakage yet",
        "subscription": "move into recurring-charge review",
        "recurring habit": "candidate for habit cap/test, not subscription savings",
        "investigate": "unclear; keep out of savings math",
    }
    return Decision(DISPLAY_NAMES[bucket], decision, notes[decision])


def parse_answers(raw: str) -> list[Decision]:
    answers = _ordered_answers(raw)
    if len(answers) > len(ORDERED_BUCKETS):
        raise ValueError("expected at most four bucket answers")
    return [_normalize(answer, bucket) for bucket, answer in answers]


def with_pending(decisions: list[Decision]) -> list[Decision]:
    by_bucket = {decision.bucket: decision for decision in decisions}
    return [
        by_bucket.get(DISPLAY_NAMES[bucket], Decision(DISPLAY_NAMES[bucket], "pending", "awaiting bucket classification"))
        for bucket in ORDERED_BUCKETS
    ]


def render(decisions: list[Decision]) -> str:
    lines = ["| Bucket | Decision | Note |", "|---|---|---|"]
    lines.extend(f"| {d.bucket} | {d.decision} | {d.note} |" for d in decisions)
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reply", nargs="?", help="bucket reply text; stdin is used if omitted")
    parser.add_argument("--show-pending", action="store_true", help="include pending rows for unanswered buckets")
    args = parser.parse_args()

    raw = args.reply if args.reply is not None else sys.stdin.read()
    try:
        decisions = parse_answers(raw)
        if args.show_pending:
            decisions = with_pending(decisions)
        print(render(decisions))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
