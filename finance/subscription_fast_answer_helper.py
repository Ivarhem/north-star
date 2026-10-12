#!/usr/bin/env python3
"""Parse the four-item subscription fast pass and estimate planned savings.

The helper is intentionally local and aggregate-only. It accepts answers in the
fixed order from finance/NEXT_ACTION.md:

    YouTube Premium, Netflix, Claude, ChatGPT

It also accepts labelled partial replies, such as:

    Netflix: cancel
    넷플 취소
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass


YOUTUBE_KRW = 14_900
NETFLIX_KRW = 17_000
CLAUDE_USD = 181

ORDERED_ITEMS = ("youtube", "netflix", "claude", "chatgpt")
ITEM_LABELS = {
    "youtube": ("youtube", "유튜브프리미엄", "유튜브", "유튭"),
    "netflix": ("netflix", "넷플릭스", "넷플"),
    "claude": ("claude", "클로드"),
    "chatgpt": ("chatgpt", "chat gpt", "챗지피티", "챗gpt", "챗 gpt"),
}


@dataclass(frozen=True)
class Decision:
    item: str
    answer: str
    record_as: str
    krw_savings: int = 0
    usd_savings: int = 0


def _tokens(raw: str) -> list[str]:
    parts = re.split(r"[,/\n;|]+", raw.lower())
    return [re.sub(r"\s+", " ", part).strip() for part in parts if part.strip()]


def _strip_label(answer: str, labels: tuple[str, ...]) -> str:
    for label in labels:
        match = re.match(
            rf"^{re.escape(label)}(?:\s+(?:premium|plan|프리미엄|플랜))?(?:은요?|는요?)?\s*(?:[:=-]|\s+)\s*(.+)$",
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


def _normalize_youtube_or_netflix(answer: str) -> str:
    answer = _strip_label(answer, ITEM_LABELS["youtube"] + ITEM_LABELS["netflix"])
    aliases = {
        "k": "keep",
        "keep": "keep",
        "유지": "keep",
        "킵": "keep",
        "c": "cancel",
        "cancel": "cancel",
        "취소": "cancel",
        "해지": "cancel",
        "i": "investigate",
        "investigate": "investigate",
        "check": "investigate",
        "확인": "investigate",
        "확인 필요": "investigate",
        "조사": "investigate",
    }
    if answer not in aliases:
        raise ValueError(f"unsupported YouTube/Netflix answer: {answer!r}")
    return aliases[answer]


def _normalize_claude(answer: str) -> str:
    answer = _strip_label(answer, ITEM_LABELS["claude"])
    aliases = {
        "downgrade": "downgrade now",
        "downgrade now": "downgrade now",
        "now": "downgrade now",
        "down": "downgrade now",
        "다운": "downgrade now",
        "다운그레이드": "downgrade now",
        "지금 다운그레이드": "downgrade now",
        "later": "later",
        "나중에": "later",
        "보류": "later",
        "keep": "keep current",
        "keep current": "keep current",
        "유지": "keep current",
        "현재 유지": "keep current",
    }
    if answer not in aliases:
        raise ValueError(f"unsupported Claude answer: {answer!r}")
    return aliases[answer]


def _normalize_chatgpt(answer: str) -> str:
    answer = _strip_label(answer, ITEM_LABELS["chatgpt"])
    aliases = {
        "": "keep",
        "k": "keep",
        "keep": "keep",
        "keep confirmed": "keep",
        "keep confirmed unless changed": "keep",
        "confirmed": "keep",
        "unchanged": "keep",
        "유지": "keep",
        "킵": "keep",
        "확인": "keep",
        "그대로": "keep",
        "changed": "changed",
        "변경": "changed",
    }
    if answer not in aliases:
        raise ValueError(f"unsupported ChatGPT answer: {answer!r}")
    return aliases[answer]


def parse_answers(raw: str) -> list[Decision]:
    answers = _ordered_answers(raw)
    if len(answers) > 4:
        raise ValueError("expected at most four answers in order")

    decisions: list[Decision] = []

    for item, raw_answer in answers:
        if item == "youtube":
            answer = _normalize_youtube_or_netflix(raw_answer)
            decisions.append(
                Decision(
                    "YouTube Premium",
                    answer,
                    "planned savings after cancellation"
                    if answer == "cancel"
                    else f"{answer} subscription decision",
                    krw_savings=YOUTUBE_KRW if answer == "cancel" else 0,
                )
            )
        elif item == "netflix":
            answer = _normalize_youtube_or_netflix(raw_answer)
            decisions.append(
                Decision(
                    "Netflix",
                    answer,
                    "planned savings after cancellation"
                    if answer == "cancel"
                    else f"{answer} subscription decision",
                    krw_savings=NETFLIX_KRW if answer == "cancel" else 0,
                )
            )
        elif item == "claude":
            answer = _normalize_claude(raw_answer)
            decisions.append(
                Decision(
                    "Claude",
                    answer,
                    "planned savings after downgrade"
                    if answer == "downgrade now"
                    else f"{answer} subscription decision",
                    usd_savings=CLAUDE_USD if answer == "downgrade now" else 0,
                )
            )
        elif item == "chatgpt":
            answer = _normalize_chatgpt(raw_answer)
            decisions.append(
                Decision(
                    "ChatGPT",
                    answer,
                    "confirmed recurring subscription" if answer == "keep" else "changed; review manually",
                )
            )
        else:
            raise ValueError(f"unsupported answer item: {item!r}")

    return decisions


def with_pending(decisions: list[Decision]) -> list[Decision]:
    decisions_by_item = {decision.item: decision for decision in decisions}
    item_names = {
        "youtube": "YouTube Premium",
        "netflix": "Netflix",
        "claude": "Claude",
        "chatgpt": "ChatGPT",
    }
    return [
        decisions_by_item.get(
            item_names[item],
            Decision(item_names[item], "pending", "awaiting Bayman's subscription decision"),
        )
        for item in ORDERED_ITEMS
    ]


def render(decisions: list[Decision]) -> str:
    savings_line = render_savings_line(decisions)
    lines = ["| Item | Answer | Record as |", "|---|---|---|"]
    for decision in decisions:
        lines.append(f"| {decision.item} | {decision.answer} | {decision.record_as} |")
    lines.append("")
    lines.append(savings_line)
    return "\n".join(lines)


def render_savings_line(decisions: list[Decision]) -> str:
    total_krw = sum(decision.krw_savings for decision in decisions)
    total_usd = sum(decision.usd_savings for decision in decisions)
    return f"Planned monthly savings: {total_krw:,} KRW + {total_usd:,} USD before FX/card fees"


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Parse fast subscription answers in order or labelled English/Korean form: "
            "YouTube, Netflix, Claude, ChatGPT."
        )
    )
    parser.add_argument(
        "answers",
        nargs="?",
        help='Comma-separated answers, e.g. "keep, cancel, downgrade now, keep".',
    )
    parser.add_argument(
        "--show-pending",
        action="store_true",
        help="Include pending rows for unanswered subscription items.",
    )
    parser.add_argument(
        "--savings-only",
        action="store_true",
        help="Print only the planned monthly savings line; realization needs separate billing evidence.",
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
    if args.savings_only:
        print(render_savings_line(decisions))
    else:
        print(render(decisions))


if __name__ == "__main__":
    main()
