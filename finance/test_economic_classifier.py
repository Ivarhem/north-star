#!/usr/bin/env python3
from __future__ import annotations

import unittest
from decimal import Decimal

from classify_banksalad_economics import classify_economic_bucket, economic_rows


def row(*, category: str, subcategory: str, description: str, amount: int, method: str = "통장") -> dict[str, object]:
    return {
        "날짜": "2026-07-01",
        "타입": "지출",
        "대분류": category,
        "소분류": subcategory,
        "내용": description,
        "금액": -amount,
        "결제수단": method,
    }


class EconomicClassifierTest(unittest.TestCase):
    def test_sensitive_buckets_are_fail_closed(self) -> None:
        self.assertEqual(classify_economic_bucket(row(
            category="금융", subcategory="카드", description="삼성카드", amount=100,
        )), "possible_card_settlement")
        self.assertEqual(classify_economic_bucket(row(
            category="금융", subcategory="이자/대출", description="대출이자상환", amount=20,
        )), "debt_interest")
        self.assertEqual(classify_economic_bucket(row(
            category="금융", subcategory="이자/대출", description="원리금", amount=80,
        )), "debt_principal_or_mixed")
        self.assertEqual(classify_economic_bucket(row(
            category="금융", subcategory="카드", description="ATM현금", amount=50,
        )), "cash_withdrawal")

    def test_buckets_reconcile_to_spending(self) -> None:
        rows = [
            row(category="금융", subcategory="이자/대출", description="원리금", amount=80),
            row(category="온라인쇼핑", subcategory="앱스토어", description="app", amount=20),
            row(category="식비", subcategory="한식", description="meal", amount=10),
            {**row(category="생활", subcategory="마트", description="refund", amount=5), "타입": "수입", "금액": 5},
        ]
        classified, monthly = economic_rows(rows)
        self.assertEqual(sum((item.amount for item in classified), Decimal()), Decimal(110))
        self.assertEqual(monthly["2026-07"]["spending"], Decimal(110))
        self.assertEqual(monthly["2026-07"]["income"], Decimal(5))


if __name__ == "__main__":
    unittest.main()
