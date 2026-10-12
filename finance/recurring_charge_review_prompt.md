# Recurring Charge Review Prompt

Aggregate-only checklist for reviewing likely subscriptions and leakage candidates from the BankSalad export. Raw transaction rows stay local.

## Current fast review

The four-subscription pass is already captured: YouTube Premium keep, Netflix
keep, Claude downgrade now, and ChatGPT keep. Do not ask that set again unless
Bayman changes one of those decisions.

Start with the current four noisy buckets before widening to Apple / NHN KCP or
local raw-row inspection:

```text
쿠팡(쿠페이): subscription / one-off-intentional / investigate
Google Play: subscription / one-off-intentional / investigate
인터넷상거래: subscription / one-off-intentional / investigate
GS25: recurring habit / one-off-intentional / investigate
```

One-line shorthand is okay:

```text
쿠팡, 구글플레이, 인터넷상거래, GS25 = intentional / subscription / investigate / habit
```

Local helper for terse or partial noisy-bucket replies:

```sh
python3 finance/noisy_bucket_answer_helper.py --show-pending "<reply>"
```

For each current bucket, mark one of:

- subscription: recurring service or membership
- one-off-intentional: intentional purchase, not leakage yet
- recurring habit: repeated small purchases worth a separate cap/test
- investigate: unclear merchant, duplicate, or gateway charge

## Top queue

| Candidate | Count | Total | Default question | Status |
|---|---:|---:|---|---|
| Apple | 221 | 13,037,900 | Which are iCloud/App Store subscriptions vs one-off purchases? | pending |
| 인터넷상거래 | 161 | 10,072,200 | Which merchant or gateway is behind these? | pending |
| 엔에이치엔케이씨피(주) | 89 | 4,947,800 | Which subscriptions or services are hidden behind NHN KCP? | pending |
| 구글플레이 | 115 | 4,464,642 | Which are Play subscriptions vs one-off app purchases? | pending |
| ANTHROPIC / Claude | 13 | 1,742,983 | Fixed Claude plan is intentional; downgrade target is USD 19. Separate API/tests from plan charges. | downgrade confirmed |
| 유튜브프리미엄 | 12 | 178,800 | Keep. | confirmed |
| Netflix.com | 9 | 153,000 | Keep. | confirmed |

Hold Apple, 인터넷상거래, NHN KCP, and Google Play at `investigate` until their account pages or receipts make the source obvious.

## Account-page-first rule

Before inspecting local raw rows for mixed buckets, check account pages or receipts that already summarize subscriptions:

| Bucket | First source | Capture |
|---|---|---|
| Apple | Apple ID subscriptions, then purchase history | service name, price, keep/cancel/investigate |
| Google Play | Play subscriptions, then order history | service name, price, keep/cancel/investigate |
| NHN KCP | email receipts or app billing pages | merchant/service behind the gateway |
| 인터넷상거래 | email receipts or largest known merchant accounts | merchant/service behind the generic label |

Only inspect raw BankSalad rows locally when account pages and receipts do not explain the charge.

## Output to capture

After review, update `finance/2026-05_monthly_review.md` with:

- confirmed monthly subscriptions
- cancel/investigate candidates
- estimated monthly savings if cancelled
- items that need raw-row inspection locally

Use this line for the fast four-item pass:

```text
Planned monthly savings: 0 KRW + 181 USD before FX/card fees
```

Fast-pass savings rules:

- Treat YouTube Premium `cancel` as planned savings of about 14,900 KRW/mo.
- Treat Netflix `cancel` as planned savings of about 17,000 KRW/mo.
- Treat Claude `downgrade now` as planned savings of about USD 181/mo.
- Do not count `keep`, `investigate`, or `later` as savings yet.
- Move planned savings to realized only after completed-action or billing evidence.

Known confirmed context:

- ChatGPT USD 200/mo: keep as fixed recurring AI subscription.
- Claude: currently USD 200/mo, target USD 19/mo; planned savings after downgrade are about USD 181/mo before FX/card fees.
- YouTube Premium: keep as fixed recurring subscription.
- Netflix: keep as fixed recurring subscription.

## Privacy note

Do not paste raw transaction rows into chat. If detail is needed, inspect locally or share only merchant/date/amount snippets by explicit choice.
