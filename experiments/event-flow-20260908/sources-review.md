# 공개 사건 흐름 초기 표본 검토

검토일: 2026-09-08. 범위: **과거 사례 2개 흐름, 6개 사건, 4개 연결**. 오늘의 뉴스나 최신 시장 상황을 제공하는 결과물이 아니다.

## 사용 가능한 흐름

1. **Stargate 계획 → Oracle 추가 용량 계약 → 신규 부지 발표.** 날짜는 각각 2025-01-21, 2025-07-22, 2025-09-23이다. 후속 문서가 앞선 계획·계약을 명시적으로 참조하므로 사업 진행의 연결을 확인할 수 있다. 투자 의향, 계약, 계획 용량을 실제 지출·가동 실적으로 바꾸어 쓰면 안 된다. ([최초 계획](https://openai.com/index/announcing-the-stargate-project/), [Oracle 계약](https://openai.com/index/stargate-advances-with-partnership-with-oracle/), [부지 발표](https://openai.com/index/five-new-stargate-sites/))

2. **NVIDIA 미국 생산 계획 → TSMC Blackwell 양산 기념 / Wistron 미국 공장 개소.** 2025-04-14 계획에서 2025-10-17 칩 제조 행사와 2026-07-21 시스템 제조 공장으로 갈라지는 구조다. 두 후속 사건 사이에는 인과 화살표를 넣지 않는다. ([미국 생산 계획](https://blogs.nvidia.com/blog/nvidia-manufacture-american-made-ai-supercomputers-us/), [TSMC 행사](https://blogs.nvidia.com/blog/tsmc-blackwell-manufacturing/), [NVIDIA의 Wistron 개소 발표](https://blogs.nvidia.com/blog/wistron-manufacturing-texas/), [Wistron 발표](https://www.wistron.com/en/Newsroom/2026-07-22))

## 날짜와 연결 검증에서 발견한 사항

- **기사 날짜를 실제 실행 날짜로 바꾸지 않았다.** 7월 Oracle 글은 계약을 발표한 날이다. 원문에 정확한 계약 체결일은 없다. 4월 NVIDIA 글 역시 생산이 이미 시작됐다고 설명할 뿐 정확한 개시일을 제공하지 않는다.
- **후속 업데이트를 과거 정보로 소급하지 않았다.** Stargate 신규 부지 글의 Wisconsin 위치는 2025-10-22 추가 정보이므로 9월 사건 요약에는 넣지 않았다.
- **URL의 날짜보다 표시 날짜와 본문을 사용했다.** Wistron 주소는 `/2026-07-22`지만 표시 날짜와 행사 설명, NVIDIA 발표는 모두 2026-07-21이다. 게시 시각과 시간대는 미확인이다.
- **사업의 연속성과 위치의 동일성을 구분했다.** 2025년 계획은 Wistron/Dallas, 개소 글은 Fort Worth라고 쓴다. 같은 미국 생산 사업이라는 명시적 설명은 있지만 두 표현을 동일 주소로 변환하지 않았다.
- **현재의 수정된 원문을 읽은 표본이다.** NVIDIA [미국 생산 개요](https://blogs.nvidia.com/blog/nvidia-and-partners-build-in-america-for-america/)는 최초 2026-07-01, 갱신 2026-08-05로 구분돼 있다. 개소와 초기 계획의 연결을 사후 확인하는 자료로만 사용했다.

## 데이터 해석 규칙

`direct_reference`는 후속 원문에 앞선 사건 또는 동일 사업의 명시적 참조가 있다는 뜻이다. 원인 규명, 투자 효용, 주가 영향의 확정을 뜻하지 않는다. 이번 표본에는 이 유형만 들어 있다. 유형별 UI를 채우기 위해 `attributed_interpretation`이나 `co_occurrence`를 지어내지 않았다.

당사자 발표를 읽고 확인한 사실과 독립적인 실적 검증은 다르다. 모든 사건에 `independent_verification: false`를 표시했다. 초기 화면은 기업 발표의 계획·행사·사업 진전을 그대로 전달해야 한다.

시세 원자료와 공개 이용 권리를 확보하지 않았기 때문에 `market_reaction`, 가격, 수익률은 모두 `null` 또는 `unavailable`이다. 관련 종목이 올랐다거나 사건 때문에 상승했다는 문구를 생성해서는 안 된다. 사용자의 Astra 관련 예시는 사실로 사용하지 않았다.

## 파일 구조

`evidence-seeds.json`은 다음 구조다.

| 최상위 키 | 내용 |
|---|---|
| `sources` | 출처 ID, 공식 URL, 게시·갱신일, 검토일, 권리 검토 상태 |
| `events` | 날짜 기준, 짧은 한국어 자체 요약, 발표의 한계, 출처 ID |
| `edges` | 연결 유형, 근거 출처, 원문 위치 설명, 연결의 한계 |
| `flows` | 표시할 사건·연결 ID 묶음과 미확인 질문 |
| `relation_types` | 직접 참조·귀속된 해석·동시 발생 정의 |
| `market_data` | 시세 미확보 상태와 이유 |
| `quality_checks` | 표본 크기, 검토 범위, 미검증 영역 |

문서 내용이나 사진을 복제한 데이터셋이 아니다. URL과 짧은 자체 작성 사실 요약, 연결 근거 위치만 저장했다. 본문 긴 인용은 없다.

## README용 메모

> 이 데이터는 공개 기업 발표를 검토한 과거 사례 표본입니다. 원문·이미지의 상업적 재사용 및 자동 수집 권한은 확인되지 않아 모든 출처를 `review_required`로 표시했습니다. URL과 짧은 자체 요약으로 로컬 구현을 검증하며, 공개 운영 전에는 사용할 출처별 이용 범위를 확인해야 합니다. 시세와 수익률은 제공하지 않습니다.

## 구현에 필요한 최소 검증

- 사건·출처·연결 ID 참조가 모두 실제 레코드로 해석되는지 확인한다.
- 계획·계약 발표를 가동·지출 확정으로 표시하지 않는다.
- 날짜·시각이 불명확하면 `null`과 날짜 기준 설명을 유지한다.
- 연결을 눌렀을 때 원문 URL과 근거 설명, 인과관계 여부를 함께 볼 수 있어야 한다.
- 데이터셋 검토일을 뉴스 사건 날짜로 사용하거나 과거 표본을 최신 뉴스로 표시하지 않는다.

이 파일들과 JSON은 첫 구현용 원자료이며, 별도 공개 게시나 데이터 수집 작업은 실행하지 않았다.
