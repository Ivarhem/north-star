#!/usr/bin/env python3
"""Parse terse debt/fixed-obligation review answers.

This helper is local and aggregate-only. It accepts answers in the fixed order
from finance/debt_fixed_obligation_review.md:

    principal_interest, lotte_capital, loan_buckets, small_services, samsung_card

It also accepts labelled partial replies, such as:

    원리금: ongoing
    신용플러스: cancel
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass


ORDERED_ITEMS = (
    "principal_interest",
    "lotte_capital",
    "loan_buckets",
    "small_services",
    "samsung_card",
)

ITEM_LABELS = {
    "principal_interest": ("principal interest", "principal+interest", "원리금", "이자887926"),
    "lotte_capital": ("lotte capital", "롯데캐피탈", "롯데캐피탈2506"),
    "loan_buckets": ("loan buckets", "대출", "대출 buckets", "대출버킷"),
    "small_services": ("small services", "신용플러스", "정보보호서비스", "서비스수수료"),
    "samsung_card": ("samsung card", "삼성카드"),
}

ITEM_NAMES = {
    "principal_interest": "원리금887926 / 이자887926",
    "lotte_capital": "롯데캐피탈2506",
    "loan_buckets": "대출 buckets",
    "small_services": "신용플러스 / 정보보호서비스",
    "samsung_card": "삼성카드 rows",
}


@dataclass(frozen=True)
class Decision:
    item: str
    answer: str
    record_as: str


def _tokens(raw: str) -> list[str]:
    parts = re.split(r"[,，、/\n;；|]+", raw.lower())
    return [re.sub(r"\s+", " ", part).strip() for part in parts if part.strip()]


def _strip_label(answer: str, labels: tuple[str, ...]) -> str:
    for label in labels:
        match = re.match(
            rf"^{re.escape(label)}(?:은요?|는요?)?\s*(?:[:=-]|\s+)\s*(.+)$",
            answer,
        )
        if match:
            return match.group(1).strip()
    return answer


def _labeled_answers(raw: str) -> dict[str, str]:
    answers: dict[str, str] = {}
    for segment in _tokens(raw):
        segment = re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", segment).strip()
        if not segment:
            continue
        for item in ORDERED_ITEMS:
            value = _strip_label(segment, ITEM_LABELS[item])
            if value != segment:
                if item in answers:
                    raise ValueError(f"duplicate answer for {item}: {segment!r}")
                answers[item] = value
                break
    return answers


def _ordered_answers(raw: str) -> list[tuple[str, str]]:
    labeled = _labeled_answers(raw)
    if labeled:
        return [(item, labeled[item]) for item in ORDERED_ITEMS if item in labeled]
    return list(zip(ORDERED_ITEMS, _tokens(raw)))


def _normalize_status(answer: str) -> str:
    aliases = {
        "o": "ongoing",
        "ongoing": "ongoing",
        "유지": "ongoing",
        "진행중": "ongoing",
        "진행 중": "ongoing",
        "현재": "ongoing",
        "계속": "ongoing",
        "상환중": "ongoing",
        "상환 중": "ongoing",
        "c": "closed",
        "closed": "closed",
        "종료": "closed",
        "끝": "closed",
        "완료": "closed",
        "완납": "closed",
        "상환완료": "closed",
        "상환 완료": "closed",
        "one-off": "one-off",
        "one off": "one-off",
        "일회성": "one-off",
        "한번": "one-off",
        "한 번": "one-off",
        "i": "investigate",
        "investigate": "investigate",
        "check": "investigate",
        "확인": "investigate",
        "조사": "investigate",
        "보류": "investigate",
        "나중에": "investigate",
    }
    if answer not in aliases:
        raise ValueError(f"unsupported debt/fixed-obligation answer: {answer!r}")
    return aliases[answer]


def _normalize_small_services(answer: str) -> str:
    aliases = {
        "k": "keep",
        "keep": "keep",
        "유지": "keep",
        "계속": "keep",
        "c": "cancel",
        "cancel": "cancel",
        "취소": "cancel",
        "해지": "cancel",
        "i": "investigate",
        "investigate": "investigate",
        "check": "investigate",
        "확인": "investigate",
        "보류": "investigate",
        "나중에": "investigate",
    }
    if answer not in aliases:
        raise ValueError(f"unsupported service-fee answer: {answer!r}")
    return aliases[answer]


def _normalize_samsung_card(answer: str) -> str:
    aliases = {
        "settlement": "settlement",
        "정산": "settlement",
        "card settlement": "settlement",
        "fee": "fee",
        "수수료": "fee",
        "duplicate": "duplicate spend",
        "duplicate spend": "duplicate spend",
        "중복": "duplicate spend",
        "i": "investigate",
        "investigate": "investigate",
        "check": "investigate",
        "확인": "investigate",
        "보류": "investigate",
        "나중에": "investigate",
    }
    if answer not in aliases:
        raise ValueError(f"unsupported Samsung Card answer: {answer!r}")
    return aliases[answer]


def parse_answers(raw: str) -> list[Decision]:
    answers = _ordered_answers(raw)
    if len(answers) > len(ORDERED_ITEMS):
        raise ValueError("expected at most five answers in order")

    decisions: list[Decision] = []
    for item, raw_answer in answers:
        raw_answer = _strip_label(raw_answer, ITEM_LABELS[item])
        if item == "small_services":
            answer = _normalize_small_services(raw_answer)
            record_as = "service fee decision; only count savings after cancellation is confirmed"
        elif item == "samsung_card":
            answer = _normalize_samsung_card(raw_answer)
            record_as = "exclude from fixed obligations until fee vs settlement is clear"
        else:
            answer = _normalize_status(raw_answer)
            record_as = (
                "fixed-obligation candidate; subtotal only after amount is confirmed"
                if answer == "ongoing"
                else f"{answer}; keep out of confirmed fixed-obligation subtotal"
            )
        decisions.append(Decision(ITEM_NAMES[item], answer, record_as))
    return decisions


def with_pending(decisions: list[Decision]) -> list[Decision]:
    decisions_by_item = {decision.item: decision for decision in decisions}
    return [
        decisions_by_item.get(
            ITEM_NAMES[item],
            Decision(ITEM_NAMES[item], "pending", "awaiting Bayman's fixed-obligation decision"),
        )
        for item in ORDERED_ITEMS
    ]


def render(decisions: list[Decision]) -> str:
    lines = ["| Item | Answer | Record as |", "|---|---|---|"]
    for decision in decisions:
        lines.append(f"| {decision.item} | {decision.answer} | {decision.record_as} |")
    lines.append("")
    lines.append(
        "Confirmed monthly fixed obligations: ___ KRW, excluding card settlements and duplicate merchant spend"
    )
    return "\n".join(lines)


def render_summary_only() -> str:
    return "Confirmed monthly fixed obligations: ___ KRW, excluding card settlements and duplicate merchant spend"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Parse terse debt/fixed-obligation answers in order or labelled English/Korean form."
    )
    parser.add_argument("answers", nargs="?", help='Comma-separated answers, e.g. "ongoing, one-off, investigate".')
    parser.add_argument("--show-pending", action="store_true", help="Include pending rows for unanswered items.")
    parser.add_argument(
        "--summary-only",
        action="store_true",
        help="Print only the monthly fixed-obligation subtotal capture line.",
    )
    args = parser.parse_args()

    raw_answers = args.answers if args.answers is not None else sys.stdin.read()
    if not raw_answers.strip():
        parser.error("answers are required as an argument or on stdin")
    try:
        decisions = parse_answers(raw_answers)
    except ValueError as exc:
        parser.error(str(exc))
    if args.show_pending:
        decisions = with_pending(decisions)
    print(render_summary_only() if args.summary_only else render(decisions))


if __name__ == "__main__":
    main()
