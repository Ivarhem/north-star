#!/usr/bin/env python3
from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from analyze_banksalad_export import (
    classify,
    load_csv,
    load_xlsx,
    money,
    parse_amount,
    parse_date,
)


BUCKET_LABELS = {
    "possible_card_settlement": "Possible card settlement (review, never auto-remove)",
    "debt_interest": "Debt interest",
    "debt_principal_or_mixed": "Debt principal or mixed principal/interest",
    "recurring_essential": "Recurring essential / statutory",
    "medical": "Medical",
    "digital": "Digital / app / subscription",
    "cash_withdrawal": "Cash withdrawal (use unresolved)",
    "everyday_or_discretionary": "Everyday or discretionary consumption",
    "financial_other": "Other financial outflow",
    "other": "Other spending",
}

CARD_ISSUERS = (
    "롯데카드", "삼성카드", "현대카드", "신한카드", "우리카드",
    "하나카드", "국민카드", "kb국민카드", "농협카드", "nh카드",
    "비씨카드", "bc카드",
)
BANK_METHOD_WORDS = ("통장", "예금", "계좌")
ESSENTIAL_SUBCATEGORIES = {
    "보험", "차량보험", "가스비", "휴대폰", "전기세", "인터넷", "세금/과태료",
}
EVERYDAY_CATEGORIES = {
    "온라인쇼핑", "식비", "생활", "패션/쇼핑", "주거/통신", "교통",
    "카페/간식", "문화/여가", "술/유흥", "자동차", "뷰티/미용", "교육/학습",
}


@dataclass(frozen=True)
class EconomicRow:
    month: str
    amount: Decimal
    bucket: str
    subcategory: str


def classify_economic_bucket(row: dict[str, object]) -> str:
    category = str(row.get("대분류") or "").strip()
    subcategory = str(row.get("소분류") or "").strip()
    description = str(row.get("내용") or "").strip().lower()
    method = str(row.get("결제수단") or "").strip().lower()

    if subcategory == "카드" and "atm" in description:
        return "cash_withdrawal"
    if any(issuer in description for issuer in CARD_ISSUERS) and any(word in method for word in BANK_METHOD_WORDS):
        return "possible_card_settlement"
    if subcategory == "이자/대출":
        return "debt_interest" if "이자" in description and "원리금" not in description else "debt_principal_or_mixed"
    if subcategory in ESSENTIAL_SUBCATEGORIES:
        return "recurring_essential"
    if category == "의료/건강":
        return "medical"
    if subcategory in {"앱스토어", "서비스구독"}:
        return "digital"
    if category in EVERYDAY_CATEGORIES:
        return "everyday_or_discretionary"
    if category == "금융":
        return "financial_other"
    return "other"


def economic_rows(rows: list[dict[str, object]]) -> tuple[list[EconomicRow], dict[str, dict[str, Decimal]]]:
    result: list[EconomicRow] = []
    monthly = defaultdict(lambda: defaultdict(Decimal))
    for row in rows:
        amount = parse_amount(row.get("금액"))
        date = parse_date(row.get("날짜"))
        month = date[:7] if date else "unknown"
        kind = classify(row, amount, "내용", "대분류", "타입")
        monthly[month][kind] += abs(amount)
        if kind != "spending":
            continue
        bucket = classify_economic_bucket(row)
        value = abs(amount)
        result.append(EconomicRow(month, value, bucket, str(row.get("소분류") or "uncategorized").strip()))
        monthly[month][bucket] += value
    return result, monthly


def build_report(source: Path, rows: list[dict[str, object]]) -> str:
    classified, monthly = economic_rows(rows)
    bucket_amounts = defaultdict(Decimal)
    bucket_counts = defaultdict(int)
    components = defaultdict(lambda: defaultdict(Decimal))
    for row in classified:
        bucket_amounts[row.bucket] += row.amount
        bucket_counts[row.bucket] += 1
        components[row.bucket][row.subcategory or "uncategorized"] += row.amount

    total = sum(bucket_amounts.values(), Decimal())
    analyzer_total = sum(values["spending"] for values in monthly.values())
    difference = total - analyzer_total
    if difference != 0:
        raise RuntimeError(f"Economic buckets do not reconcile: {difference}")

    lines = [
        "# BankSalad Economic Cash-flow Classification",
        "",
        "Aggregate-only deterministic classification. Raw rows remain local.",
        "",
        f"- Source: `{source.name}`",
        f"- Rows analyzed locally: {len(rows)}",
        f"- Analyzer-classified spending: {money(analyzer_total)} KRW",
        f"- Economic buckets: {money(total)} KRW",
        f"- Reconciliation difference: {money(difference)} KRW (PASS)",
        "",
        "## Economic buckets",
        "",
        "| Bucket | Rows | Amount (KRW) | Share |",
        "|---|---:|---:|---:|",
    ]
    for bucket in BUCKET_LABELS:
        amount = bucket_amounts[bucket]
        share = (amount / total * 100) if total else Decimal()
        lines.append(f"| {BUCKET_LABELS[bucket]} | {bucket_counts[bucket]} | {money(amount)} | {share:.1f}% |")

    lines += [
        "",
        "## Monthly decision view",
        "",
        "| Month | Income | Spending | Net cash flow | Card-settlement review | Debt principal/mixed | Debt interest | Medical | Digital |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for month in sorted(monthly):
        values = monthly[month]
        net = values["income"] - values["spending"]
        lines.append(
            f"| {month} | {money(values['income'])} | {money(values['spending'])} | {money(net)}"
            f" | {money(values['possible_card_settlement'])} | {money(values['debt_principal_or_mixed'])}"
            f" | {money(values['debt_interest'])} | {money(values['medical'])} | {money(values['digital'])} |"
        )

    dated_months = [month for month in sorted(monthly) if month != "unknown"]
    full_months = dated_months[1:-1] if len(dated_months) > 2 else dated_months
    full_income = sum((monthly[m]["income"] for m in full_months), Decimal())
    full_spending = sum((monthly[m]["spending"] for m in full_months), Decimal())
    full_settlement = sum((monthly[m]["possible_card_settlement"] for m in full_months), Decimal())
    full_principal = sum((monthly[m]["debt_principal_or_mixed"] for m in full_months), Decimal())
    observed_net = full_income - full_spending
    settlement_scenario = observed_net + full_settlement
    economic_scenario = settlement_scenario + full_principal
    month_count = Decimal(len(full_months) or 1)
    full_everyday = sum((monthly[m]["everyday_or_discretionary"] for m in full_months), Decimal())
    full_digital = sum((monthly[m]["digital"] for m in full_months), Decimal())
    full_essential = sum((monthly[m]["recurring_essential"] for m in full_months), Decimal())
    lines += [
        "",
        f"## Interior-month scenarios ({len(full_months)} months)",
        "",
        f"- Observed net cash flow: {money(observed_net)} KRW.",
        f"- If every review-bucket card settlement duplicates underlying card transactions: {money(settlement_scenario)} KRW.",
        f"- If the debt principal/mixed bucket were entirely principal as well: {money(economic_scenario)} KRW.",
        "- The latter two are reconciliation bounds, not realized savings or verified accounting profit.",
        "- Loan statements are required to split principal from interest; card statements are required to prove settlement duplication.",
        "",
        "### Monthly averages across the interior months",
        "",
        f"- Income: {money(full_income / month_count)} KRW.",
        f"- Observed spending: {money(full_spending / month_count)} KRW.",
        f"- Observed net cash flow: {money(observed_net / month_count)} KRW.",
        f"- Debt principal/mixed: {money(full_principal / month_count)} KRW.",
        f"- Everyday/discretionary plus digital: {money((full_everyday + full_digital) / month_count)} KRW.",
        f"- Recurring essential/statutory: {money(full_essential / month_count)} KRW.",
        "",
        "## Largest components by bucket",
        "",
    ]
    for bucket in BUCKET_LABELS:
        values = sorted(components[bucket].items(), key=lambda item: item[1], reverse=True)[:5]
        if not values:
            continue
        lines.append(f"### {BUCKET_LABELS[bucket]}")
        lines.append("")
        for subcategory, amount in values:
            lines.append(f"- {subcategory}: {money(amount)} KRW")
        lines.append("")

    lines += [
        "## Interpretation guardrails",
        "",
        "- Cash-flow deficit and economic expense are different questions.",
        "- Possible card settlements remain included in observed cash flow until duplication is proven.",
        "- Debt principal/mixed remains included in cash flow and is never called savings.",
        "- Everyday or discretionary consumption is not automatically avoidable leakage.",
        "- This report supports one bounded reconciliation decision; it does not authorize banking access or financial action.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Classify a BankSalad export into aggregate economic cash-flow buckets.")
    parser.add_argument("export", type=Path)
    parser.add_argument("--markdown-output", type=Path, required=True)
    args = parser.parse_args()
    source = args.export.expanduser()
    rows = load_xlsx(source) if source.suffix.lower() in {".xlsx", ".xlsm"} else load_csv(source)
    output = args.markdown_output.expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(build_report(source, rows), encoding="utf-8")
    print(f"Aggregate economic report written: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
