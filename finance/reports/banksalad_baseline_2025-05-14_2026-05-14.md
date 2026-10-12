# BankSalad Monthly Baseline

Aggregate-only output from `finance/analyze_banksalad_export.py`.

- Rows analyzed: 2354
- Detected columns: date=날짜, amount=금액, desc=내용, category=대분류, type=타입

## Monthly baseline

| Month | Income | Spending | Transfers | Net before transfers |
|---|---:|---:|---:|---:|
| 2025-05 | 37,502 | 8,469,305 | 3,430,726 | -8,431,803 |
| 2025-06 | 4,101,316 | 38,989,738 | 69,730,233 | -34,888,422 |
| 2025-07 | 4,071,182 | 7,702,120 | 15,800,507 | -3,630,938 |
| 2025-08 | 4,071,187 | 4,976,404 | 12,670,766 | -905,217 |
| 2025-09 | 7,461,277 | 4,432,299 | 10,107,233 | 3,028,978 |
| 2025-10 | 3,969,680 | 5,968,448 | 20,362,640 | -1,998,768 |
| 2025-11 | 5,054,016 | 5,226,339 | 22,749,760 | -172,323 |
| 2025-12 | 4,071,191 | 7,138,330 | 17,289,702 | -3,067,139 |
| 2026-01 | 4,071,234 | 4,131,006 | 37,139,247 | -59,772 |
| 2026-02 | 6,282,307 | 7,437,710 | 18,257,131 | -1,155,403 |
| 2026-03 | 5,735,228 | 4,824,595 | 32,264,733 | 910,633 |
| 2026-04 | 4,275,604 | 5,297,739 | 7,294,393 | -1,022,135 |
| 2026-05 | 6,039,447 | 5,799,764 | 15,089,449 | 239,683 |

## Top spending categories

- 금융: 47,684,041
- 온라인쇼핑: 44,209,759
- 식비: 7,393,639
- 생활: 4,271,725
- 주거/통신: 1,557,730
- 패션/쇼핑: 1,380,262
- 교통: 1,054,853
- 카페/간식: 995,390
- 술/유흥: 470,000
- 의료/건강: 460,000
- 문화/여가: 439,680
- 자동차: 332,608
- 뷰티/미용: 131,610
- 교육/학습: 12,500

## Top merchants / descriptions

- Lotte Capital: 32,196,849
- Apple: 13,037,900
- Loan principal/interest: 12,840,111
- 인터넷상거래: 10,072,200
- 엔에이치엔케이씨피(주): 4,947,800
- 쿠팡(쿠페이): 4,836,654
- Google Play: 4,464,642
- Claude / Anthropic: 1,742,983
- Coupang Eats: 1,641,739
- 멘야시노기: 1,482,000
- 코스트코코리아: 1,462,290
- 이니시스_빌링2: 1,358,598
- 쿠팡(업그레이드): 1,036,881
- GS The Fresh: 973,100
- 롯데카드(주): 757,927
- GS25: 720,550
- Korea City Gas: 633,890
- 삼성카드(주): 612,256
- 영동홈마트논현점: 602,170
- KT: 476,280

## Recurring candidates

- Apple [온라인쇼핑]: 221 charges
- 인터넷상거래 [온라인쇼핑]: 161 charges
- GS25 [생활]: 136 charges
- Google Play [온라인쇼핑]: 115 charges
- 엔에이치엔케이씨피(주) [온라인쇼핑]: 89 charges
- 영동홈마트논현점 [생활]: 77 charges
- GS The Fresh [생활]: 72 charges
- 씨유(CU)트윈시티남산타워점 [생활]: 71 charges
- Coupang Eats [식비]: 55 charges
- Seven Eleven [생활]: 55 charges
- Loan principal/interest [금융]: 53 charges
- 멘야시노기 [식비]: 44 charges
- 투썸플레이스논현역점 [카페/간식]: 40 charges
- 쿠팡(쿠페이) [온라인쇼핑]: 32 charges
- T-money [교통]: 28 charges
- Starbucks [카페/간식]: 28 charges
- 씨유(CU)용산게이트웨이점 [생활]: 22 charges
- 이삭토스트 [식비]: 21 charges
- 씨유(CU) 논현광명점 [생활]: 16 charges
- 코스트코코리아 [온라인쇼핑]: 14 charges
- Claude / Anthropic [온라인쇼핑]: 13 charges
- 다이소 [생활]: 13 charges
- Korea City Gas [주거/통신]: 12 charges
- 안심쇼핑 서비스 [온라인쇼핑]: 12 charges
- 유튜브프리미엄 [온라인쇼핑]: 12 charges
- 신용플러스 [금융]: 12 charges
- KT [주거/통신]: 12 charges
- 정보보호서비스 이용수수료 [금융]: 11 charges
- Baemin [식비]: 11 charges
- 삼성카드(주) [금융]: 10 charges

## Review prompts

- Which recurring candidates are intentional?
- Which merchants should be normalized/merged?
- Any spending category that looks misclassified?
