# U0 기능·포맷·자원 결정
| 이전 기능 | 처리 | 이유/영향 |
|---|---|---|
| universe_scout/curator DB 모든 일봉 순회 | 공식 registry 전체 목록 선별 + 순환 시세수집/순수지표 | 기존 price_bars 포함 범위와 거래소 명부는 다름 |
| 80봉 및20/60/120 변화·거래량 | 실제 확보봉으로 계산, 부족 null | 252봉 미만의252고점 표현 제거 |
| 공시위험 건수/결측0 | 공시coverage 없으면 unknown | 누락을 무위험으로 만들지 않음 |
| discovery static seeds/market mover seeds | 공식 master로 대체 | 전시장 명부가 아닌 수동seed 재복제하지 않음 |
| funnel 여러 latest 혼합 | 같은 run/generation coverage | 서로 다른 시도·정상0를 혼합하지 않음 |
| 구형14cron/Mac ops | 재개하지 않음 | 현재 guarded 일일 cycle 하나에 통합 |

공식5 ZIP의 내려받기 hash는 receipt와 일치 대조한다. cp949, KR 후미227/221문자(공식예제228/222는 newline 포함), US 헤더없는24TSV 빈필드 보존. 공식 예제의 TLS disable/extractall/pandas 실행은 사용하지 않는다.
초기정책: KR200/US200 GET상한, 시장별600초, request interval>=1초. 5master 최대75초·기존20feed최대300초와 가격1200초 후 분석/게시225초 여유라는 상한 설계이며 실제 처리시간 보장이 아니다. supervisor1800초는 유지한다.
순위몫50%+미분석/오래전 요청순 순환몫50%, 첫회차에는 목록 선별 메타만 사용. 미국 거래량/시총 없음은null. 요청 개수는 발견/추천 수 제한이 아니다.
US master realtime code NAS...와 dailyprice DNAS... 차이는 확인했다. 전체시장 접두규칙은 명시정책 근거가 필요하며 자동추정하지 않는다. 별도 operator 질문/미검증 운영 범위로 기록한다.
