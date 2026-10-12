# BankSalad Monthly Baseline

Aggregate-only output from `finance/analyze_banksalad_export.py`.

- Rows analyzed: 222
- Detected columns: date=날짜, amount=금액, desc=내용, category=대분류, type=타입

## Monthly baseline

| Month | Income | Spending | Transfers | Net before transfers |
|---|---:|---:|---:|---:|
| 2026-04 | 37 | 2,657,146 | 3,146,746 | -2,657,109 |
| 2026-05 | 6,039,447 | 5,799,764 | 15,089,449 | 239,683 |

## Top spending categories

- 온라인쇼핑: 4,915,169
- 금융: 1,388,354
- 식비: 829,200
- 생활: 391,890
- 카페/간식: 201,210
- 패션/쇼핑: 198,757
- 문화/여가: 125,000
- 술/유흥: 120,000
- 주거/통신: 105,780
- 교통: 102,550
- 뷰티/미용: 72,000
- 의료/건강: 7,000

## Top merchants / descriptions

- 쿠팡(쿠페이): 3,231,864
- Loan principal/interest: 1,254,596
- Google Play: 462,800
- 인터넷상거래: 419,213
- Claude / Anthropic: 365,023
- GS25: 165,500
- 동북풍미양꼬치: 163,000
- Apple: 144,000
- 롯데카드(주): 138,857
- 삼성카드: 132,055
- 멘야시노기: 122,000
- 쿠팡(업그레이드): 115,209
- 건대포항막회: 115,000
- T-money: 93,950
- 언더더씨: 89,000
- 코스트코코리아: 82,635
- 포끼루끼: 78,000
- 돼지꿈: 72,000
- 유니클로 케이에스넷: 59,900
- Coupang Eats: 56,900

## Recurring candidates

- GS25 [생활]: 28 charges
- Google Play [온라인쇼핑]: 17 charges
- 인터넷상거래 [온라인쇼핑]: 14 charges
- T-money [교통]: 7 charges
- GS The Fresh [생활]: 7 charges
- Loan principal/interest [금융]: 7 charges
- 투썸플레이스논현역점 [카페/간식]: 6 charges
- 쿠팡(쿠페이) [온라인쇼핑]: 6 charges
- 영동홈마트논현점 [생활]: 6 charges
- 토프레스 성수우림점 [카페/간식]: 4 charges
- Seven Eleven [생활]: 4 charges
- Starbucks [카페/간식]: 3 charges
- 멘야시노기 [식비]: 3 charges

## Review prompts

- Which recurring candidates are intentional?
- Which merchants should be normalized/merged?
- Any spending category that looks misclassified?
