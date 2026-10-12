# BankSalad Monthly Baseline

Aggregate-only output from `finance/analyze_banksalad_export.py`.

- Rows analyzed: 13
- Detected columns: date=날짜, amount=금액, desc=내용, category=대분류, type=타입

## Monthly baseline

| Month | Income | Spending | Transfers | Net before transfers |
|---|---:|---:|---:|---:|
| 2026-05 | 4,833,111 | 813,300 | 1,000,000 | 4,019,811 |

## Top spending categories

- 금융: 643,000
- 온라인쇼핑: 100,600
- 주거/통신: 39,700
- 식비: 23,500
- 생활: 6,500

## Top merchants / descriptions

- Loan principal/interest: 643,000
- KT: 39,700
- Apple: 29,800
- Claude / Anthropic: 29,000
- Coupang Eats: 23,500
- Netflix.com: 17,000
- 유튜브프리미엄: 14,900
- Google Play: 9,900
- GS25: 6,500

## Recurring candidates

- None detected

## Review prompts

- Which recurring candidates are intentional?
- Which merchants should be normalized/merged?
- Any spending category that looks misclassified?
