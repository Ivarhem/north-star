# BankSalad Monthly Baseline

Aggregate-only output from `finance/analyze_banksalad_export.py`.

- Rows analyzed: 2193
- Detected columns: date=날짜, amount=금액, desc=내용, category=대분류, type=타입

## Monthly baseline

| Month | Income | Spending | Transfers | Net before transfers |
|---|---:|---:|---:|---:|
| 2025-07 | 0 | 532,210 | 0 | -532,210 |
| 2025-08 | 4,071,187 | 4,976,404 | 12,670,766 | -905,217 |
| 2025-09 | 7,461,277 | 4,432,299 | 10,107,233 | 3,028,978 |
| 2025-10 | 3,969,680 | 5,968,448 | 20,362,640 | -1,998,768 |
| 2025-11 | 5,054,016 | 5,226,339 | 22,749,760 | -172,323 |
| 2025-12 | 4,071,191 | 7,138,330 | 17,289,702 | -3,067,139 |
| 2026-01 | 4,071,234 | 4,131,006 | 37,139,247 | -59,772 |
| 2026-02 | 6,282,307 | 7,437,710 | 18,257,131 | -1,155,403 |
| 2026-03 | 5,735,228 | 4,824,595 | 32,264,733 | 910,633 |
| 2026-04 | 4,275,604 | 5,387,889 | 7,294,393 | -1,112,285 |
| 2026-05 | 6,039,449 | 10,196,260 | 21,514,035 | -4,156,811 |
| 2026-06 | 4,475,616 | 5,055,985 | 30,140,173 | -580,369 |
| 2026-07 | 7,401,874 | 7,186,226 | 9,189,290 | 215,648 |

## Top spending categories

- 온라인쇼핑: 31,498,438
- 금융: 18,266,362
- 식비: 7,625,416
- 생활: 4,433,245
- 의료/건강: 3,438,190
- 패션/쇼핑: 1,883,264
- 주거/통신: 1,600,350
- 교통: 1,094,450
- 카페/간식: 1,002,360
- 문화/여가: 527,680
- 술/유흥: 459,000
- 자동차: 360,936
- 뷰티/미용: 291,510
- 교육/학습: 12,500

## Top merchants / descriptions

- Loan principal/interest: 15,309,799
- 인터넷상거래: 12,078,673
- 쿠팡(쿠페이): 4,976,614
- Google Play: 4,775,142
- 서울아산병원: 3,087,290
- Claude / Anthropic: 2,101,969
- Apple: 1,877,100
- Coupang Eats: 1,821,197
- 코스트코코리아: 1,570,970
- 멘야시노기: 1,404,500
- 쿠팡(업그레이드): 1,382,508
- 이니시스_빌링2: 1,358,598
- 롯데카드(주): 1,096,129
- GS The Fresh: 940,200
- 삼성카드(주): 876,304
- GS25: 863,350
- 영동홈마트논현점: 630,160
- Korea City Gas: 624,830
- KT: 476,280
- T-money: 444,550

## Recurring candidates

- 인터넷상거래 [온라인쇼핑]: 191 charges
- GS25 [생활]: 145 charges
- Google Play [온라인쇼핑]: 117 charges
- 영동홈마트논현점 [생활]: 83 charges
- GS The Fresh [생활]: 71 charges
- Loan principal/interest [금융]: 67 charges
- Coupang Eats [식비]: 59 charges
- 씨유(CU)트윈시티남산타워점 [생활]: 53 charges
- 투썸플레이스논현역점 [카페/간식]: 44 charges
- Apple [온라인쇼핑]: 43 charges
- 멘야시노기 [식비]: 41 charges
- 쿠팡(쿠페이) [온라인쇼핑]: 38 charges
- Seven Eleven [생활]: 36 charges
- T-money [교통]: 35 charges
- Starbucks [카페/간식]: 20 charges
- 씨유(CU)용산게이트웨이점 [생활]: 18 charges
- 이삭토스트 [식비]: 16 charges
- Claude / Anthropic [온라인쇼핑]: 15 charges
- Baemin [식비]: 14 charges
- 코스트코코리아 [온라인쇼핑]: 14 charges
- 유튜브프리미엄 [온라인쇼핑]: 12 charges
- 신용플러스 [금융]: 12 charges
- KT [주거/통신]: 12 charges
- 쿠팡(업그레이드) [온라인쇼핑]: 12 charges
- Korea City Gas [주거/통신]: 12 charges
- 다이소 [생활]: 12 charges
- 안심쇼핑 서비스 [온라인쇼핑]: 12 charges
- 갤럭시아_구인증 [온라인쇼핑]: 11 charges
- 삼성카드(주) [금융]: 11 charges
- 셀렉토커피신논현점 [카페/간식]: 11 charges

## Review prompts

- Which recurring candidates are intentional?
- Which merchants should be normalized/merged?
- Any spending category that looks misclassified?
