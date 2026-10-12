# BankSalad Column Mapping Notes

`analyze_banksalad_export.py` auto-detects common Korean/English headers. If an export fails, use this file to record the actual headers and add them to the script.

## Expected semantic fields

| Semantic field | Common headers already handled | Notes |
|---|---|---|
| Date | `date`, `일자`, `날짜`, `거래일`, `거래일시`, `사용일`, `승인일` | Used for monthly grouping |
| Amount | `amount`, `금액`, `거래금액`, `이용금액`, `출금`, `입금`, `결제금액` | Negative/positive signs are inferred from text where possible |
| Description | `description`, `merchant`, `memo`, `내용`, `적요`, `가맹점`, `사용처`, `거래내용`, `메모` | Used for merchant/recurring candidates |
| Category | `category`, `카테고리`, `분류`, `대분류`, `소분류` | Used for category baseline |
| Type | `type`, `거래구분`, `수입/지출`, `입출금` | Helps classify income/transfer/spending; `입금`/`출금` alone should not be treated as transfer |

## If detection fails

1. Open the export locally and copy only the header row, not transaction rows.
2. Add missing header names to the relevant list in `analyze_banksalad_export.py`.
3. Re-run `python3 -m py_compile finance/analyze_banksalad_export.py`.
4. Re-run the analyzer.

## Privacy boundary

It is usually safe to share only the header row for debugging. Do not share raw transactions unless Bayman explicitly approves.
