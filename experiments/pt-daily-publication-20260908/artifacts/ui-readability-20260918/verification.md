# CR015 로컬 검증 결과

2026-09-18 · host ivarhemui-MacBookPro.local · account ivarhem.

## 결과

로컬 소스 적용 완료. 최종 9개 Node 검사 파일, 60/60 통과(실패·취소·건너뜀 0). 기존 검사는 변경하지 않았고 가독성·필터·복귀 검사 두 파일을 추가했다. 새 research/KIS 합성 생산경로 fixture를 실제 렌더러에 입력했다. 가격 계산·자격·원래 시점·목표/손절 미산정·실패와 0건·readonly/auth 회귀 검사를 포함한다.

Goal-linked verification-only receipt `paper-trader-ui-readability-20260918`: verified, currentVerified/sourceCurrent/goalCurrent true. 정본은 `/Users/ivarhem/.local/state/codex-goal-work/paper-trader-ui-readability-20260918.json`. 이 기록은 운영 소유권 변경이나 새 목표 생성이 아니다. receipt의 24개 파일 범위 밖인 홈 UI 문서/지침은 별도 final-hashes.json으로 보존한다.

## 실제 브라우저 관찰

127.0.0.1 전용 합성 서버에서 현재 assets를 그대로 제공했다. 실제 시장·계정·운영 서비스는 사용하지 않았다. 합성 KIS KR/US 게시 2건에 긴 이름·만료·미산정 표시용 복제 1건을 추가한 UI 자료이며 운영 결과가 아니다.

- 1440×1000: 추천 카드 3열, 이름/티커·기준가/기준일·목표/손절·간단한 근거·유의 사항 확인.
- 390×844: 카드 한 열. 페이지 clientWidth/scrollWidth 모두 375px(스크롤바 제외). 긴 이름과 미산정 상태를 숨기지 않음.
- 키보드 Enter로 기본 details 펼침, 전체 사실·반대 근거·가격 출처와 계산 기록 접근 확인.
- 전체 상세→목록 복귀 후 펼침 1개와 스크롤 1318px 복원 확인. 정규화된 URL 기본값 차이로 생긴 복귀 누락을 수정하고 앱 회귀 검사 추가.
- 실제 form에서 KR·현재 유효·비교표 선택→1건 확인. 상세 후 시장 KR/비교표 유지.
- 모바일 비교표: 페이지 너비 375px와 scrollWidth 375px, 표 영역 341px와 내부 scrollWidth 911px. 처음 확인한 접근성 문구의 외부 넘침을 상대 위치 컨테이너로 수정 후 재확인.
- viewport 임시 변경은 검사 후 reset.

화면: [데스크톱 카드](desktop-cards.png), [모바일 카드](mobile-card.png), [비교표](comparison-table.png), [모바일 비교표](mobile-comparison.png). 앞의 카드 화면은 최종 CSS의 표/보조 문구 위치 수정 전 캡처이며 카드의 표시 내용·레이아웃은 동일하다. 모바일 비교표는 수정 후 캡처다.

## 증거의 한계

200% 브라우저 확대는 확인하지 못했다. 브라우저 탭 키 입력에서 배율 변화가 관측되지 않았고, 네이티브 Chrome 접근은 도구에서 승인되지 않아 중단했다. 이를 확대 검증 통과로 계산하지 않는다. 390px 반응형 검증은 실제 수행했다.

git diff --check 통과. dirty 기준선은 baseline.json 및 before/assets에 보존했고 reset/commit/deploy를 수행하지 않았다. 테스트 통과와 로컬 화면 검증은 운영 반영·사용자 가독성 만족·경제적 성과를 입증하지 않는다. 운영 배포와 이후 사용 평가는 별도다.

## 변경된 지침

홈 design.md에 하네스 문서임을 명시하고 ui-design.md로 연결했다. 홈 AGENTS.md에 UI 작업에만 공통 원칙을 읽도록 연결했다. 제품 docs/UI_DESIGN.md, PRD CR015, AGENTS의 CR015 링크가 기존 표현 배치와 새 원칙의 우선관계를 설명한다. 보존해야 할 CR011/CR014 데이터 계약과 운영 경계를 분리했다. 다른 제품의 지침 전체를 감사하거나 메모리를 변경한 것은 아니다.
