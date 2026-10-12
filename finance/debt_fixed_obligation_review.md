# Debt / Fixed Obligation Review

Aggregate-only queue from the BankSalad export. Raw transaction rows stay local.

Source reports:

- `finance/reports/banksalad_baseline_2025-05-14_2026-05-14.md`
- `finance/reports/banksalad_merchant_clusters_2025-05-14_2026-05-14.md`

## Why this exists

Debt, loan, interest, card settlement, and finance-service rows should not be mixed into lifestyle spending. This file keeps them separate so the monthly baseline can show:

- lifestyle spend
- fixed debt/finance obligations
- transfers/card settlements
- true discretionary leakage candidates

## Initial aggregate queue

| Candidate | Category | Count | Total | First-pass treatment | Confirmed monthly obligation |
|---|---|---:|---:|---|---:|
| 롯데캐피탈2506 | 금융 | 2 | 32,196,849 | debt/capital payment; inspect separately | pending |
| 원리금887926 | 금융 | 15 | 8,932,187 | loan principal+interest candidate | pending |
| 이자887926 | 금융 | 3 | 274,146 | loan interest candidate | pending |
| 대출 | 금융 | 19 | 3,360,688 | loan-related candidate | pending |
| 대출이자상환 | 금융 | 3 | 145,132 | loan interest repayment candidate | pending |
| 대출이자3422 | 금융 | 6 | 51,038 | loan interest candidate | pending |
| 신용플러스 | 금융 | 12 | 22,362 | recurring finance/service fee candidate | pending |
| 정보보호서비스 이용수수료 | 금융 | 11 | 9,900 | recurring finance/service fee candidate | pending |
| 삼성카드(주) / 삼성카드 | 금융 | 12 | 870,893 | card settlement or card-related fee; avoid double count | pending |

## Aggregate Monthly Estimate

This is not a confirmed obligation schedule. It is only a quick sizing view from
aggregate count and total, useful for deciding which items Bayman should verify
first.

| Candidate | Count | Total | Avg per observed charge | Verification priority |
|---|---:|---:|---:|---|
| 롯데캐피탈2506 | 2 | 32,196,849 | 16,098,424 | high impact; verify ongoing vs one-off separately |
| 원리금887926 | 15 | 8,932,187 | 595,479 | likely recurring debt schedule; verify current status |
| 이자887926 | 3 | 274,146 | 91,382 | pair with `원리금887926` before subtotaling |
| 대출 | 19 | 3,360,688 | 176,878 | loan-related bucket; needs local/account clarification |
| 대출이자상환 | 3 | 145,132 | 48,377 | interest repayment candidate |
| 대출이자3422 | 6 | 51,038 | 8,506 | small interest candidate |
| 삼성카드(주) / 삼성카드 | 12 | 870,893 | 72,574 | keep out of obligations until settlement/fee status is clear |
| 신용플러스 | 12 | 22,362 | 1,864 | small recurring service-fee candidate |
| 정보보호서비스 이용수수료 | 11 | 9,900 | 900 | small recurring service-fee candidate |

First verification pass should answer only:

```text
원리금887926 / 이자887926: ongoing / closed / investigate
롯데캐피탈2506: ongoing / closed / one-off / investigate
대출 buckets: ongoing / closed / investigate
신용플러스 / 정보보호서비스: keep / cancel / investigate
삼성카드 rows: settlement / fee / duplicate spend / investigate
```

Subtotal capture line after verification:

```text
Confirmed monthly fixed obligations: ___ KRW, excluding card settlements and duplicate merchant spend
```

Optional local helper:

```bash
python3 finance/debt_fixed_obligation_answer_helper.py --show-pending "원리금: 진행중, 롯데캐피탈: 일회성"
```

It accepts ordered answers or labelled English/Korean replies and renders only
aggregate decision rows. It does not inspect raw transactions or calculate a
confirmed subtotal. Korean shorthand such as `상환중`, `완납`, and `해지`
also works. Deferred replies such as `보류` and `나중에` are recorded as
`investigate`. Commas, slashes, Korean/full-width punctuation, and
newline-separated answers are accepted. For a monthly-review paste line only,
add `--summary-only`.

## Review rules

1. Mark an item as a fixed obligation only when it is a real recurring payment Bayman still expects.
2. Keep card settlements separate from merchant spending to avoid double-counting.
3. If an item is historical, one-off, refunded, or transfer-like, exclude it from ongoing monthly fixed obligations.
4. Use aggregate summaries first; inspect raw local rows only if Bayman explicitly approves or does it locally.

## Fast local-check order

Use this order to minimize raw-row inspection:

1. Confirm recurring loan/debt candidates first: `원리금887926`, `이자887926`, `대출이자3422`, `대출이자상환`.
2. Treat `롯데캐피탈2506` as high impact but not automatically monthly because the aggregate count is only 2; verify whether it is ongoing, closed, or a one-off settlement.
3. Treat `신용플러스` and `정보보호서비스 이용수수료` as small recurring service-fee candidates; cancel/reclassify only if Bayman does not need them.
4. Keep `삼성카드(주) / 삼성카드` outside fixed obligations until it is clear whether rows are card settlement, card fees, or duplicate merchant spend.

Do not add any amount to the confirmed monthly fixed-obligation subtotal until Bayman verifies the item is still expected going forward.

## Next output

After confirmation, add a monthly fixed-obligation subtotal to `finance/2026-05_monthly_review.md` and use it in the USD 10k target-gap view.
