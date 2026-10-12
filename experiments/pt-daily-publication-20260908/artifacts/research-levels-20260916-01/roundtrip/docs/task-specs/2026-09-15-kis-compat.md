# CR012 compat-01

PT-002/003/008/009/010; GOAL_BRIEF.md가 이번 범위다. 최초121 source 후보는 보존한다.
기존 access_token/expires_at_epoch/issued_at cache를 명시 legacy_readonly로 재사용하고, 시세 credential 파일에서 허용키만 해석한다. 파일/캐시 원본·process env를 수정하지 않는다. false는 true 기본값보다 우선한다. 실제 요청 snapshot과 기간 산정 시각은 수집/평가 시각과 별도로 보존한다.

수용: mode600/소유자/regular/nosymlink/크기·변경·유한 만료와60초 여유 검사, legacy 실패에서도 tokenPOST0, 기존 managed 명시 모드 유지. credential 일반 KEY=VALUE/quoted만 허용, 중복/확장/실행/모순 거절·비밀가림·계좌키 폐기. 세션+grace 경계 전 요청을 경계 후 재생성하지 않음, 변조 요청 거절과 최신 자격 별도 보류. 기존 KIS 연결 영향 검사만 수행한다.

operator 제공 국내1/미국8 GET 성공·tokenPOST0·rsym8 확인은 접속/shape 근거다. Native는 실제 cache/credential/API/서비스/계좌/Chrome에 접근하지 않는다. 추천 게시/20세션 자격 성공을 그 probe에서 추정하지 않는다. 관련 소스·합성 검사·patch/rollback을 compat-01에 고정한다.
