# Monthly Economic Freedom Review Checklist

Use this at the start of each month after BankSalad/export data is available.

## 1. Data intake

- [ ] Collect latest BankSalad CSV/XLSX export
- [ ] Run `python3 finance/analyze_banksalad_export.py <export>`
- [ ] Save aggregate output into the monthly note or baseline template

## 2. Cashflow baseline

- [ ] Confirm income vs real spending
- [ ] Separate transfers/internal movements from actual expenses
- [ ] Identify top 10 categories and top 20 merchants
- [ ] Note any one-off expenses that should not become baseline

## 3. Recurring charges

- [x] Four-item fast pass closed: YouTube Premium keep, Netflix keep, Claude downgrade now, ChatGPT keep
- [ ] Continue with the current noisy-bucket pass: `쿠팡(쿠페이)`, `Google Play`, `인터넷상거래`, `GS25`
- [ ] Mark each noisy bucket as subscription / one-off-intentional / recurring habit / investigate
- [ ] For terse replies, format aggregate-only decisions with `python3 finance/noisy_bucket_answer_helper.py --show-pending "<reply>"`; accepted shorthand includes `monthly`, `자동 결제`, `인앱 구매`, `온라인 쇼핑`, and `잘 모름`
- [ ] Count realized savings only after completed-action or billing evidence; the Claude downgrade decision represents ~USD 181/mo planned savings only
- [x] Record `Planned monthly savings: 0 KRW + 181 USD before FX/card fees`
- [x] Record `Realized monthly savings: 0 KRW + 0 USD` until verification
- [ ] Keep gateway/mixed buckets as Investigate until account pages or local raw-row checks clarify them
- [ ] Estimate monthly leakage from unused or duplicate services

## 4. Debt / fixed obligations

- [ ] Review `finance/debt_fixed_obligation_review.md`
- [ ] Confirm which loan/debt/service-fee rows are still expected going forward
- [ ] Keep card settlements separate from merchant spending to avoid double-counting
- [ ] Record monthly fixed-obligation subtotal separately from lifestyle spending
- [ ] Use `Confirmed monthly fixed obligations: ___ KRW, excluding card settlements and duplicate merchant spend`
- [ ] For terse replies, format aggregate-only decisions with `python3 finance/debt_fixed_obligation_answer_helper.py --show-pending "<reply>"`; use `--summary-only` for the subtotal capture line

## 5. USD 10k target gap

- [ ] Record USD/KRW rate used
- [ ] Compute KRW target for USD 10,000 monthly spending power
- [ ] Record next-year target after the 5% annual raise
- [ ] Compare target against current monthly passive/recurring income
- [ ] Keep active salary out of the financial-independence coverage number
- [ ] Use `python3 finance/target_gap_calculator.py --fx 1400 --current 0 --scenario-current 2500000 --scenario-current 5000000 --scenario-current 7500000` to compare passive-income scenarios if the real amount is not settled yet
- [ ] Identify the single biggest controllable gap driver

Input guardrail:

- Use the passive-income input stub in `finance/usd10k_target_gap_scenarios.md`
  before running the target-gap calculator, so active labor income does not get
  counted as financial-independence coverage.

## 6. Next month actions

Pick at most 3:

- [ ] One visibility improvement
- [ ] One leakage reduction
- [ ] One small revenue/automation experiment

Low-friction candidates:

- [x] Four-item subscription pass closed and savings recorded
- [ ] Current four noisy buckets checked from account pages or aggregate context only
- [ ] Apple / NHN KCP held until the smaller noisy-bucket pass is done
- [ ] Debt/fixed-obligation subtotal confirmed separately from card settlements
- [ ] Two-week delivery + convenience snack cap chosen from `finance/food_convenience_leakage_review.md`, or explicitly skipped
