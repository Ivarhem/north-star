# 핵심 일일 게시 경로

기존 pipeline 실행 순서와 정책은 보존했다. 새 core commit은
`profit_improvement_monitor` 다음, `strategy_director`와 후속 연구/평가 루프 전에
같은 Python 프로세스에서 실행한다. 기존 aftermarket evidence 호출도 유지한다.
별도 background worker나 cron을 추가하지 않는다.

기준 pipeline 내부에는 evidence publication checkpoint가 없었다. evidence는
기존 aftermarket stage에서 읽었다. 이제 필수 결과가 준비되는 지점에서 동일 evidence
store로 먼저 게시할 수 있다. 기존 raw `recommendations_latest` 및 legacy static/API
mirrors는 여전히 기존 stage의 mutable working outputs이다. 원자성 보장은 이 변경의
**투자 근거 일일 게시 generation과 범주별 참조**에 해당하며, 모든 legacy mirror를
하나의 transaction으로 묶었다는 주장은 하지 않는다. 기존 API/auth/URL은 보존했다.

## 조사한 이동 후보

| 후보 | 실제 생산/소비 근거 | 판단 |
|---|---|---|
| paper_fund_historical_replay | fund_admission_replay_agent.py의 canonical season, end_day, overlay eligibility, replay_coverage_days가 hist를 직접 읽음. 조건에 따라 실제 fund 후보에 포함 | 현재 경로 유지. diagnostic 과거 관측만으로 당일 의존성이 사라졌다고 볼 수 없음 |
| recommendation_market_context | recommendation_agent 선언 입력, fund_health_regime의 종목별 stress/risk_multiplier 입력. context agent 자체도 fund consensus/common universe를 읽음 | 현재 경로 유지. 이전 출력의 허용 연령/버전/용도가 입증되지 않았으므로 뒤로 옮기지 않음 |
| research_hypothesis → experiment_spec_compiler → planner → runner → evidence_judge → experiment_ledger | 생성 파일은 research_hypotheses/specs/plan/results/judge/ledger. recommendation/issue/mover를 읽는 소비자이나 네 evidence 원본 또는 이미 실행한 gate의 생산자가 아님 | core commit 뒤에서 기존 추적 상태로 실행. 단계 삭제/비활성화/모델 호출 추가 없음 |

후속 guardian/executor는 기존 연구 승인 정책을 그대로 실행한다. 이 구현은 승인 루프,
권한, budgets, generation cap, controller에 관여하지 않는다. 다음 pipeline에서 읽을
연구 결과를 현재 게시의 필요조건으로 새로 추가하거나 오래된 자료 허용 규칙을 만들지 않는다.

## 게이트와 실패 정책

`core_publication.publish`는 기존 `pipeline_state.result_state`를 사용한다. config의
필수 stage, critic/risk/regime/committee, lifecycle, 필수 출력과 실패한 실제 입력을
소비한 gate, integrity 및 미선언 writer 결과를 확인한다. 추천 artifact의 명시적
pipeline_run_id가 현재 실행과 일치해야 한다. 실패·누락·identity 불명은 추천 게시를
차단한다. 정상으로 수행된 0건과 실패 배열은 다르다. 추천 자격 비트/판정 코드는 바꾸지 않는다.

이슈·급등 관측은 독립적인 자료 유효성을 충족할 때 게시할 수 있다. 그 scope packet에
추천 record를 넣지 않으므로 설명 범주를 통해 실패한 추천 자격을 노출하지 않는다.
범주별 결과는 해당 generation의 source revisions만 사용한다. 전체 시도는 하나라도
미충족하면 partial/failed이며, 범주의 이전 유효 결과가 없으면 unavailable이다.

연구가 core 이후 실패하면 pipeline의 기존 단계 이력/last_attempt는 partial/failed로
남는다. 이미 commit한 evidence generation은 연구 단계가 수정하지 않는다. evidence
status는 evidence 시도, pipeline status는 전체 시도이며 같은 실행 성공이라고 합치지 않는다.

## 원자성·멱등성·writer 소유권

기존 cron flock/timeout/중복 실행 정책과 pipeline writer audit/ignore 목록은 그대로다.
새 호출은 동기 함수이며 새 subprocess가 아니다. 기존 evidence writer와 동일 DB의
`BEGIN IMMEDIATE`를 획득한 뒤 입력 loader를 실행한다. detail/revision/original rationale,
scope pointer, 성공 attempt를 한 transaction에서 commit한다. 예외는 전부 rollback하고
별도 실패 attempt만 기록한다. 새 detail 이후/commit 직전 fault에서 다른 reader가
완전한 이전 generation만 읽는 것을 합성 SQLite로 검증했다.

같은 입력은 같은 immutable snapshot을 재사용한다. pointer도 같은 scope content이면
재발급하지 않는다. 이미 더 최신 attempted_at이 commit됐으면 뒤늦은 오래된 invocation은
superseded로 반환하고 pointer를 되돌리지 않는다. SQLite write lock 안에서 loader를
실행하는 기존 계약과 함께 overlapping writer를 보호한다. 과거 run ID는 시각에서 만들지 않는다.

새 DB write 경로는 stage manifest에 명시했다. 미선언 writer allowlist/ignore는 한 항목도
확대하지 않았다. `/tmp/opendart_financials_latest.json` 미선언 변경 탐지 회귀도 유지했다.
SQL 원자성 근거는 [Python sqlite3 transaction control](https://docs.python.org/3.12/library/sqlite3.html#transaction-control)이며 실제 장애 주입 결과와 구분한다.

## 단계별 inventory

아래 표는 실제 ordered add call, manifest/config, agent의 직접 literal read를
AST로 추출한 것이다. 조건부 실행도 남겼다. 동적/library/DB 조회 전체를 자동 입증하는
표는 아니며 위 이동 후보는 소스 본문까지 수동 추적했다. 새 게시 경계 이외 순서는 같다.
기계 판독 원본은 `artifacts/dependency-inventory.json`, 재생성은
`artifacts/dependency_inventory.py`다.

| 단계 | 필수/선언 입력; 직접 읽기 | 출력 | 소비처 | 게이트/수명주기 |
|---|---|---|---|---|
| pipeline_smoke_check | 선언 없음 | pipeline_smoke_check_latest.json | 아래 수동 감사/외부 조회 | 필수 / active |
| universe_discovery | 선언 없음 | universe_discovery_latest.json | recommendation_funnel | 선택 정책 / active |
| investor_flow_seed | 선언 없음 | investor_flow_seed_latest.json | kis_flow_context, fund_health_regime, kr_multi_evidence_signal_scout | 선택 정책 / active |
| market_mover_seed | 선언 없음 | market_mover_seed_latest.json | alpha_fast_lane, research_hypothesis | 선택 정책 / active |
| daily_price_refresh | 선언 없음 | daily_price_refresh_latest.json | kis_quote_reference, recommendation_funnel, suborg_summary | 선택 정책 / active |
| smbs_fx_import | 선언 없음 | smbs_fx_import_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / active |
| kis_quote_reference | daily_price_refresh_latest.json, recommendations_latest.json | kis_quote_reference_latest.json | kis_risk_context, kis_recommendation_enrichment, kis_recommendation_enrichment_post_committee | 선택 정책 / active |
| kis_flow_context | investor_flow_seed_latest.json, recommendations_latest.json | kis_flow_context_latest.json | kis_recommendation_enrichment, kis_recommendation_enrichment_post_committee | 선택 정책 / active |
| kis_sellside_opinion | fund_recommendation_consensus_latest.json, recommendations_latest.json | kis_sellside_opinion_latest.json | kis_recommendation_enrichment, kis_recommendation_enrichment_post_committee | 선택 정책 / active |
| kis_risk_context | kis_quote_reference_latest.json, recommendations_latest.json | kis_risk_context_latest.json | kis_recommendation_enrichment, kis_recommendation_enrichment_post_committee | 선택 정책 / active |
| opendart_disclosures | 선언 없음 | opendart_disclosures_latest.json | suborg_summary | 선택 정책 / active |
| sec_edgar_disclosures | 선언 없음 | sec_edgar_disclosures_latest.json | suborg_summary | 선택 정책 / active |
| disclosure_impact | 선언 없음 | disclosure_impact_latest.json | recommendation_agent_after_disclosure, org_evaluator | 선택 정책 / active |
| universe_curator | 선언 없음 | universe_curator_latest.json | recommendation_funnel | 선택 정책 / active |
| opendart_financials | 선언 없음 | opendart_financials_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / active |
| data_quality | 선언 없음 | data_quality_latest.json | recommendation_funnel, suborg_summary | 필수 / active |
| strategy_generator | 선언 없음 | strategy_candidates_latest.json | fund_registry, internal_signal_board | 선택 정책 / active |
| capacity_planner | 선언 없음 | validation_capacity_planner_latest.json | simulation_validation_worker, suborg_summary | 선택 정책 / active |
| simulation_validation_worker | common_universe_latest.json, recommendations_latest.json, strategy_success_optimizer_latest.json, validation_capacity_planner_latest.json | simulation_validation_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / active |
| discovery_validation | 선언 없음 | discovery_validation_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / active |
| strategy_novelty_pruner | 선언 없음 | strategy_novelty_pruner_latest.json | internal_signal_board | 선택 정책 / active |
| strategy_lifecycle | 선언 없음 | strategy_lifecycle_latest.json | fund_eligible_strategy_pool, multiple_testing_guard, suborg_summary | 필수 / active |
| active_strategy_balancer | 선언 없음 | active_strategy_balancer_latest.json | internal_signal_board, suborg_summary | 선택 정책 / active |
| strategy_tail_risk_filter | 선언 없음 | strategy_tail_risk_filter_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / active |
| strategy_success_optimizer | 선언 없음 | strategy_success_optimizer_latest.json | simulation_validation_worker, org_improvement_guardian, org_architecture_review, suborg_summary | 선택 정책 / active |
| market_context | 선언 없음 | market_context_latest.json | strategy_context_router, fund_recommendation_consensus, recommendation_market_context, market_regime_gate, internal_signal_board, kr_multi_evidence_signal_scout, suborg_summary | 선택 정책 / active |
| market_shock_mover_scout | 선언 없음 | market_shock_mover_scout_latest.json | research_hypothesis | 선택 정책 / active |
| supply_close_strength_scout | 선언 없음 | supply_close_strength_scout_latest.json | kr_multi_evidence_signal_scout | 선택 정책 / active |
| theme_spillover_backtest | 선언 없음 | theme_spillover_backtest_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / active |
| market_issue_scout | 선언 없음 | market_issue_scout_latest.json | market_issue_narrative, event_thesis, next_trade_issue_context, market_regime_gate, suborg_summary | 선택 정책 / active |
| market_news_issue_scout | 선언 없음 | market_news_issue_scout_latest.json | market_issue_narrative, event_thesis, next_trade_issue_context, market_regime_gate, suborg_summary | 선택 정책 / active |
| market_issue_narrative | market_issue_scout_latest.json, market_news_issue_scout_latest.json | market_issue_narrative_latest.json, market_issue_scout_latest.json | event_thesis, next_trade_issue_context, market_regime_gate, suborg_summary | 선택 정책 / active |
| prediction_market_signal | 선언 없음 | prediction_market_signal_latest.json | event_thesis | 선택 정책 / active |
| event_thesis | market_issue_narrative_latest.json, market_issue_scout_latest.json, market_news_issue_scout_latest.json, prediction_market_signal_latest.json | event_thesis_latest.json | next_trade_issue_context | 선택 정책 / active |
| next_trade_issue_context | event_thesis_latest.json, market_issue_narrative_latest.json, market_issue_scout_latest.json, market_news_issue_scout_latest.json, recommendations_latest.json | next_trade_issue_context_latest.json | recommendation_market_context | 선택 정책 / active |
| market_context_director | 선언 없음 | market_context_director_latest.json | suborg_summary | 선택 정책 / active |
| short_horizon_profit_profile | 선언 없음 | short_horizon_profit_profile_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / active |
| volatility_harvest_retest | 선언 없음 | volatility_harvest_retest_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / active |
| strategy_context_router | market_context_latest.json, recommendation_audit_latest.json, regime_segmentation_latest.json | strategy_context_router_latest.json | recommendation_agent, recommendation_agent_after_disclosure | 선택 정책 / active |
| common_universe | 선언 없음 | common_universe_latest.json | simulation_validation_worker, fund_universe_provenance, recommendation_market_context, recommendation_agent, recommendation_agent_after_disclosure, suborg_summary | 선택 정책 / active |
| krx_pit_universe_ingestion | paper_fund_price_replay_latest.json | krx_pit_universe_ingestion_latest.json | fund_admission_replay | 선택 정책 / unknown |
| fund_universe_provenance | common_universe_latest.json | fund_universe_provenance_latest.json | paper_fund_price_replay, org_improvement_guardian | 선택 정책 / active |
| data_steward | recommendations_latest.json | data_steward_latest.json | research_org_orchestrator, suborg_summary | 선택 정책 / active |
| paper_fund_simulator | recommendations_latest.json | paper_fund_simulator_latest.json | fund_admission_replay, fund_registry, fund_consensus, fund_recommendation_consensus | 선택 정책 / active |
| paper_fund_historical_replay | 선언 없음 | paper_fund_historical_replay_latest.json | fund_admission_replay, fund_registry | 선택 정책 / active |
| paper_fund_price_replay | fund_universe_provenance_latest.json | 선언 없음 | 아래 수동 감사/외부 조회 | 선택 정책 / active |
| paper_fund_price_replay_admission_backfill | paper_fund_price_replay_latest.json | 선언 없음 | 아래 수동 감사/외부 조회 | 선택 정책 / active |
| fund_admission_replay | krx_pit_universe_ingestion_latest.json, paper_fund_historical_replay_latest.json, paper_fund_price_replay_latest.json, paper_fund_simulator_latest.json | fund_admission_replay_latest.json | fund_registry, org_improvement_guardian | 선택 정책 / active |
| fund_registry | fund_admission_replay_latest.json, paper_fund_historical_replay_latest.json, paper_fund_price_replay_latest.json, paper_fund_simulator_latest.json, strategy_candidates_latest.json | fund_registry_latest.json | fund_performance_evaluator, fund_recommendation_consensus, fund_specialist_consensus, org_evaluator, org_improvement_guardian, suborg_summary | 선택 정책 / active |
| fund_performance_evaluator | fund_registry_latest.json, fund_trade_history_latest.json, paper_fund_price_replay_latest.json | fund_performance_evaluator_latest.json | fund_eligible_strategy_pool, fund_risk_guardian, fund_health_regime, fund_consensus, fund_recommendation_consensus, fund_specialist_consensus, committee_fund_universe, org_evaluator, org_improvement_guardian, suborg_summary | 선택 정책 / active |
| fund_eligible_strategy_pool | fund_performance_evaluator_latest.json, strategy_lifecycle_latest.json | fund_eligible_strategy_pool_latest.json | fund_recommendation_consensus | 선택 정책 / active |
| fund_risk_guardian | fund_performance_evaluator_latest.json, fund_trade_history_latest.json | fund_risk_guardian_latest.json | fund_consensus, fund_recommendation_consensus, org_evaluator, org_improvement_guardian, suborg_summary | 선택 정책 / active |
| fund_health_regime | fund_performance_evaluator_latest.json, fund_recommendation_consensus_latest.json, investor_flow_seed_latest.json, recommendation_market_context_latest.json | fund_health_regime_latest.json | fund_consensus, fund_recommendation_consensus | 선택 정책 / active |
| fund_consensus | fund_health_regime_latest.json, fund_performance_evaluator_latest.json, fund_risk_guardian_latest.json, paper_fund_price_replay_latest.json, paper_fund_simulator_latest.json | fund_consensus_latest.json | recommendation_agent, recommendation_agent_after_disclosure, current_recommendation_validation, kr_multi_evidence_signal_scout, org_evaluator, suborg_summary | 선택 정책 / active |
| fund_recommendation_consensus | fund_eligible_strategy_pool_latest.json, fund_health_regime_latest.json, fund_performance_evaluator_latest.json, fund_registry_latest.json, fund_risk_guardian_latest.json, market_context_latest.json, paper_fund_price_replay_latest.json, paper_fund_simulator_latest.json, recommendation_market_context_latest.json, recommendations_latest.json, strategy_context_outcome_ledger_latest.json, fund_recommendation_consensus_latest | fund_recommendation_consensus_latest.json | kis_sellside_opinion, fund_health_regime, fund_specialist_consensus, committee_fund_universe, recommendation_market_context, alpha_fast_lane, recommendation_desk_lead, org_improvement_guardian | 선택 정책 / active |
| fund_specialist_consensus | fund_performance_evaluator_latest.json, fund_recommendation_consensus_latest.json, fund_registry_latest.json | fund_specialist_consensus_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / active |
| committee_fund_universe | fund_performance_evaluator_latest.json, fund_recommendation_consensus_latest.json | committee_fund_universe_latest.json | recommendation_agent | 선택 정책 / active |
| fund_director | 선언 없음 | fund_director_latest.json | research_org_orchestrator, suborg_summary | 선택 정책 / active |
| recommendation_market_context | common_universe_latest.json, fund_recommendation_consensus_latest.json, market_context_latest.json, next_trade_issue_context_latest.json, recommendations_latest.json | recommendation_market_context_latest.json | fund_health_regime, fund_recommendation_consensus, recommendation_agent, recommendation_agent_after_disclosure, kr_multi_evidence_signal_scout | 선택 정책 / active |
| recommendation_agent | committee_fund_universe_latest.json, common_universe_latest.json, fund_consensus_latest.json, kr_recommendation_audit_repair_latest.json, recommendation_audit_latest.json, recommendation_market_context_latest.json, strategy_context_router_latest.json, kr_recommendation_audit_repair_latest, recommendation_audit_latest | recommendations_latest.json | kis_quote_reference, kis_flow_context, kis_sellside_opinion, kis_risk_context, simulation_validation_worker, next_trade_issue_context, data_steward, paper_fund_simulator, fund_recommendation_consensus, recommendation_market_context, disclosure_impact_recommendations, kis_recommendation_enrichment, recommendation_critic, portfolio_risk_manager, market_regime_gate, investment_committee, kis_recommendation_enrichment_post_committee, internal_signal_board, alpha_fast_lane, current_recommendation_validation, recommendation_outcome_tracker, recommendation_funnel, selective_admission_gate, recommendation_horizon_router, extreme_direction_score, profit_improvement_monitor, org_evaluator, research_hypothesis, research_experiment_ledger, org_improvement_guardian, research_org_orchestrator, org_architecture_review, suborg_summary | 필수 / active |
| disclosure_impact_recommendations | recommendations_latest.json | disclosure_impact_latest.json | recommendation_agent_after_disclosure, org_evaluator | 선택 정책 / active |
| recommendation_agent_after_disclosure | common_universe_latest.json, disclosure_impact_latest.json, fund_consensus_latest.json, kr_recommendation_audit_repair_latest.json, recommendation_audit_latest.json, recommendation_market_context_latest.json, strategy_context_router_latest.json, kr_recommendation_audit_repair_latest, recommendation_audit_latest | recommendations_latest.json | kis_quote_reference, kis_flow_context, kis_sellside_opinion, kis_risk_context, simulation_validation_worker, next_trade_issue_context, data_steward, paper_fund_simulator, fund_recommendation_consensus, recommendation_market_context, disclosure_impact_recommendations, kis_recommendation_enrichment, recommendation_critic, portfolio_risk_manager, market_regime_gate, investment_committee, kis_recommendation_enrichment_post_committee, internal_signal_board, alpha_fast_lane, current_recommendation_validation, recommendation_outcome_tracker, recommendation_funnel, selective_admission_gate, recommendation_horizon_router, extreme_direction_score, profit_improvement_monitor, org_evaluator, research_hypothesis, research_experiment_ledger, org_improvement_guardian, research_org_orchestrator, org_architecture_review, suborg_summary | 필수 / active |
| kis_recommendation_enrichment | kis_flow_context_latest.json, kis_quote_reference_latest.json, kis_risk_context_latest.json, kis_sellside_opinion_latest.json, recommendations_latest.json | kis_recommendation_enrichment_latest.json, recommendations_latest.json | kis_quote_reference, kis_flow_context, kis_sellside_opinion, kis_risk_context, simulation_validation_worker, next_trade_issue_context, data_steward, paper_fund_simulator, fund_recommendation_consensus, recommendation_market_context, disclosure_impact_recommendations, recommendation_critic, portfolio_risk_manager, market_regime_gate, investment_committee, kis_recommendation_enrichment_post_committee, internal_signal_board, alpha_fast_lane, current_recommendation_validation, recommendation_outcome_tracker, recommendation_funnel, selective_admission_gate, recommendation_horizon_router, extreme_direction_score, profit_improvement_monitor, org_evaluator, research_hypothesis, research_experiment_ledger, org_improvement_guardian, research_org_orchestrator, org_architecture_review, suborg_summary | 선택 정책 / active |
| recommendation_critic | recommendations_latest.json | recommendation_critic_latest.json, recommendation_opinions_critic_latest.json | investment_committee, recommendation_funnel, org_evaluator | 필수 / active |
| portfolio_risk_manager | recommendations_latest.json | portfolio_risk_latest.json, recommendation_opinions_portfolio_latest.json | investment_committee | 필수 / active |
| market_regime_gate | market_context_latest.json, market_issue_scout_latest.json, market_news_issue_scout_latest.json, recommendation_audit_latest.json, recommendations_latest.json | market_regime_gate_latest.json, recommendation_opinions_regime_latest.json | investment_committee, recommendation_desk_lead, org_evaluator, suborg_summary | 필수 / active |
| investment_committee | recommendation_audit_latest.json, recommendation_opinions_critic_latest.json, recommendation_opinions_portfolio_latest.json, recommendation_opinions_regime_latest.json, recommendations_latest.json | recommendations_latest.json, investment_committee_latest.json | kis_quote_reference, kis_flow_context, kis_sellside_opinion, kis_risk_context, simulation_validation_worker, next_trade_issue_context, data_steward, paper_fund_simulator, fund_recommendation_consensus, recommendation_market_context, disclosure_impact_recommendations, kis_recommendation_enrichment, recommendation_critic, portfolio_risk_manager, market_regime_gate, kis_recommendation_enrichment_post_committee, internal_signal_board, alpha_fast_lane, current_recommendation_validation, recommendation_outcome_tracker, recommendation_funnel, selective_admission_gate, recommendation_horizon_router, extreme_direction_score, profit_improvement_monitor, org_evaluator, research_hypothesis, research_experiment_ledger, org_improvement_guardian, research_org_orchestrator, org_architecture_review, suborg_summary | 필수 / active |
| kis_recommendation_enrichment_post_committee | investment_committee_latest.json, kis_flow_context_latest.json, kis_quote_reference_latest.json, kis_risk_context_latest.json, kis_sellside_opinion_latest.json, recommendations_latest.json | kis_recommendation_enrichment_latest.json, recommendations_latest.json | kis_quote_reference, kis_flow_context, kis_sellside_opinion, kis_risk_context, simulation_validation_worker, next_trade_issue_context, data_steward, paper_fund_simulator, fund_recommendation_consensus, recommendation_market_context, disclosure_impact_recommendations, kis_recommendation_enrichment, recommendation_critic, portfolio_risk_manager, market_regime_gate, investment_committee, internal_signal_board, alpha_fast_lane, current_recommendation_validation, recommendation_outcome_tracker, recommendation_funnel, selective_admission_gate, recommendation_horizon_router, extreme_direction_score, profit_improvement_monitor, org_evaluator, research_hypothesis, research_experiment_ledger, org_improvement_guardian, research_org_orchestrator, org_architecture_review, suborg_summary | 선택 정책 / active |
| oversold_recovery | 선언 없음 | oversold_recovery_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / default_off |
| shadow_recommendations | 선언 없음 | shadow_recommendations_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / default_off |
| internal_signal_board | active_strategy_balancer_latest.json, market_context_latest.json, recommendation_audit_latest.json, recommendations_latest.json, strategy_candidates_latest.json, strategy_novelty_pruner_latest.json | internal_signal_board_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / active |
| paper_trader_integrity | 선언 없음 | paper_trader_integrity_latest.json | org_evaluator, suborg_summary | 선택 정책 / active |
| alpha_fast_lane | fund_recommendation_consensus_latest.json, market_mover_seed_latest.json, recommendations_latest.json | alpha_fast_lane_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / default_off |
| current_recommendation_validation | fund_consensus_latest.json, recommendations_latest.json | current_recommendation_validation_latest.json | org_evaluator, org_improvement_guardian, org_architecture_review | 선택 정책 / active |
| committee_performance_ledger | 선언 없음 | committee_performance_ledger_latest.json | agent_ablation_evaluator | 선택 정책 / active |
| agent_ablation_evaluator | committee_performance_ledger_latest.json | agent_ablation_evaluation_latest.json | profit_improvement_monitor | 선택 정책 / active |
| recommendation_outcome_tracker | recommendations_latest.json | recommendation_outcomes_latest.json | recommendation_score_calibrator, recommendation_horizon_router, multiple_testing_guard, suborg_summary | 선택 정책 / active |
| strategy_context_outcome_ledger | 선언 없음 | strategy_context_outcome_ledger_latest.json | fund_recommendation_consensus, selective_admission_gate, org_evaluator | 선택 정책 / active |
| recommendation_funnel | daily_price_refresh_latest.json, data_quality_latest.json, investment_committee_latest.json, recommendation_critic_latest.json, recommendations_latest.json, universe_curator_latest.json, universe_discovery_latest.json, universe_scout_latest.json | recommendation_funnel_latest.json | org_evaluator, org_architecture_review, suborg_summary | 선택 정책 / active |
| recommendation_calibration | 선언 없음 | recommendation_calibration_latest.json | research_org_orchestrator, suborg_summary | 선택 정책 / active |
| recommendation_score_calibrator | recommendation_outcomes_latest.json | recommendation_score_calibrator_latest.json | selective_admission_gate, profit_improvement_monitor | 선택 정책 / active |
| selective_admission_gate | recommendation_score_calibrator_latest.json, recommendations_latest.json, strategy_context_outcome_ledger_latest.json | selective_admission_gate_latest.json | recommendation_horizon_router, profit_improvement_monitor | 선택 정책 / active |
| recommendation_horizon_router | recommendation_outcomes_latest.json, recommendations_latest.json, selective_admission_gate_latest.json | recommendation_horizon_router_latest.json | profit_improvement_monitor | 선택 정책 / active |
| extreme_direction_score | recommendations_latest.json | extreme_direction_score_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / active |
| supply_weight_evaluator | 선언 없음 | supply_weight_evaluator_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / active |
| investor_flow_outcome_evaluator | 선언 없음 | investor_flow_outcome_evaluator_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / active |
| target_return_adjustment_evaluator | 선언 없음 | target_return_adjustment_evaluator_latest.json | org_evaluator | 선택 정책 / active |
| recommendation_desk_lead | fund_recommendation_consensus_latest.json, market_regime_gate_latest.json | recommendation_desk_lead_latest.json | research_org_orchestrator, suborg_summary | 선택 정책 / active |
| recommendation_audit | 선언 없음 | recommendation_audit_latest.json | strategy_context_router, recommendation_agent, recommendation_agent_after_disclosure, market_regime_gate, investment_committee, internal_signal_board, kr_recommendation_audit_repair, outcome_attribution, experiment_escalation, us_route_eligibility, research_hypothesis, experiment_spec_compiler, org_improvement_guardian, org_architecture_review, suborg_summary | 선택 정책 / active |
| kr_recommendation_audit_repair | recommendation_audit_full_latest.json, recommendation_audit_latest.json | kr_recommendation_audit_repair_latest.json | recommendation_agent, recommendation_agent_after_disclosure, org_improvement_guardian | 선택 정책 / active |
| outcome_attribution | recommendation_audit_latest.json | recommendation_audit_latest.json | strategy_context_router, recommendation_agent, recommendation_agent_after_disclosure, market_regime_gate, investment_committee, internal_signal_board, kr_recommendation_audit_repair, experiment_escalation, us_route_eligibility, research_hypothesis, experiment_spec_compiler, org_improvement_guardian, org_architecture_review, suborg_summary | 선택 정책 / active |
| exit_policy_optimizer | 선언 없음 | exit_policy_optimizer_latest.json | research_hypothesis | 선택 정책 / active |
| market_route_audit | 선언 없음 | market_route_audit_latest.json | us_route_eligibility, experiment_spec_compiler | 선택 정책 / active |
| kr_entry_signal_scout | 선언 없음 | kr_entry_signal_scout_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / default_off |
| kr_multi_evidence_signal_scout | fund_consensus_latest.json, investor_flow_seed_latest.json, market_context_latest.json, recommendation_market_context_latest.json, supply_close_strength_scout_latest.json | kr_multi_evidence_signal_scout_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / active |
| audit_tail_quarantine_scout | 선언 없음 | audit_tail_quarantine_scout_latest.json | experiment_spec_compiler, suborg_summary | 선택 정책 / active |
| positive_cohort_scout | 선언 없음 | positive_cohort_scout_latest.json | experiment_spec_compiler, suborg_summary | 선택 정책 / default_off |
| experiment_escalation | recommendation_audit_latest.json | experiment_escalation_latest.json | experiment_spec_compiler, suborg_summary | 선택 정책 / active |
| us_route_eligibility | market_route_audit_latest.json, market_route_retest_latest.json, recommendation_audit_full_latest.json, recommendation_audit_latest.json | us_route_eligibility_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / default_off |
| multiple_testing_guard | recommendation_outcomes_latest.json, strategy_lifecycle_latest.json | multiple_testing_guard_latest.json | profit_improvement_monitor, strategy_director | 선택 정책 / active |
| profit_improvement_monitor | agent_ablation_evaluation_latest.json, multiple_testing_guard_latest.json, recommendation_horizon_router_latest.json, recommendation_score_calibrator_latest.json, recommendations_latest.json, selective_admission_gate_latest.json | profit_improvement_monitor_latest.json | research_hypothesis, experiment_spec_compiler | 선택 정책 / active |
| strategy_director | multiple_testing_guard_latest.json | strategy_director_latest.json | experiment_spec_compiler, research_org_orchestrator, suborg_summary | 선택 정책 / active |
| org_evaluator | current_recommendation_validation_latest.json, disclosure_impact_latest.json, fund_consensus_latest.json, fund_performance_evaluator_latest.json, fund_registry_latest.json, fund_risk_guardian_latest.json, investment_committee_latest.json, market_regime_gate_latest.json, paper_fund_price_replay_latest.json, paper_trader_integrity_latest.json, recommendation_aftermarket_review_latest.json, recommendation_critic_latest.json, recommendation_funnel_latest.json, recommendations_latest.json, research_evidence_judge_latest.json, research_experiment_ledger_latest.json, research_experiment_plan_latest.json, research_experiment_results_latest.json, research_hypotheses_latest.json, research_pipeline_latest.json, stock_research_org_latest.json, strategy_context_outcome_ledger_latest.json, target_return_adjustment_evaluator_latest.json | research_org_evaluation_latest.json | org_improvement_guardian, research_org_orchestrator, suborg_summary, executive_director | 선택 정책 / active |
| research_hypothesis | exit_policy_optimizer_latest.json, market_mover_seed_latest.json, market_shock_mover_scout_latest.json, profit_improvement_monitor_latest.json, recommendation_audit_latest.json, recommendations_latest.json, research_org_orchestrator_latest.json | research_hypotheses_latest.json | org_evaluator, research_experiment_ledger, research_org_orchestrator | 선택 정책 / active |
| experiment_spec_compiler | audit_tail_quarantine_scout_latest.json, experiment_escalation_latest.json, market_route_audit_latest.json, positive_cohort_scout_latest.json, profit_improvement_monitor_latest.json, recommendation_audit_latest.json, research_queue_latest.json, strategy_director_latest.json | research_experiment_specs_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / active |
| experiment_planner | 선언 없음 | research_experiment_plan_latest.json | org_evaluator, experiment_runner, research_experiment_ledger, org_improvement_guardian, research_org_orchestrator, suborg_summary | 선택 정책 / active |
| experiment_runner | research_experiment_plan_latest.json | research_experiment_results_latest.json | org_evaluator, evidence_judge, research_experiment_ledger, suborg_summary | 선택 정책 / active |
| evidence_judge | research_experiment_results_latest.json | research_evidence_judge_latest.json | org_evaluator, research_experiment_ledger, org_improvement_guardian, research_org_orchestrator | 선택 정책 / active |
| research_experiment_ledger | recommendations_latest.json, research_evidence_judge_latest.json, research_experiment_plan_latest.json, research_experiment_results_latest.json, research_hypotheses_latest.json | research_experiment_ledger_latest.json | org_evaluator, org_improvement_guardian, research_org_orchestrator | 선택 정책 / active |
| org_improvement_guardian | current_recommendation_validation_latest.json, fund_admission_replay_latest.json, fund_performance_evaluator_latest.json, fund_recommendation_consensus_latest.json, fund_registry_latest.json, fund_risk_guardian_latest.json, fund_universe_provenance_latest.json, investment_committee_latest.json, kr_recommendation_audit_repair_latest.json, paper_fund_price_replay_latest.json, recommendation_audit_latest.json, recommendations_latest.json, research_evidence_judge_latest.json, research_experiment_ledger_latest.json, research_experiment_plan_latest.json, research_org_evaluation_latest.json, research_pipeline_latest.json, stop_timeout_quarantine_retest_latest.json, strategy_success_optimizer_latest.json | org_improvement_guardian_latest.json, org_improvement_ledger_latest.json | improvement_executor, research_org_orchestrator, org_architecture_review, suborg_summary | 선택 정책 / active |
| improvement_executor | org_improvement_ledger_latest.json, org_improvement_ledger.json, *.json | improvement_executor_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / active |
| research_org_orchestrator | data_steward_latest.json, fund_director_latest.json, governance_director_latest.json, org_improvement_ledger_latest.json, recommendation_calibration_latest.json, recommendation_desk_lead_latest.json, recommendations_latest.json, research_evidence_judge_latest.json, research_experiment_ledger_latest.json, research_experiment_plan_latest.json, research_hypotheses_latest.json, research_org_evaluation_latest.json, strategy_director_latest.json | research_org_orchestrator_latest.json | research_hypothesis, org_architecture_review | 선택 정책 / active |
| org_architecture_review | current_recommendation_validation_latest.json, org_improvement_guardian_latest.json, recommendation_aftermarket_review_latest.json, recommendation_audit_latest.json, recommendation_funnel_latest.json, recommendations_latest.json, research_org_orchestrator_latest.json, research_pipeline_latest.json, strategy_success_optimizer_latest.json | org_architecture_review_latest.json | suborg_summary, executive_director | 선택 정책 / active |
| governance_director | 선언 없음 | governance_director_latest.json | research_org_orchestrator, suborg_summary | 선택 정책 / active |
| suborg_summary | active_strategy_balancer_latest.json, audit_tail_quarantine_scout_latest.json, common_universe_latest.json, daily_price_refresh_latest.json, data_quality_latest.json, data_steward_latest.json, experiment_escalation_latest.json, fund_consensus_latest.json, fund_director_latest.json, fund_org_summary_latest.json, fund_performance_evaluator_latest.json, fund_registry_latest.json, fund_risk_guardian_latest.json, governance_director_latest.json, investment_committee_latest.json, market_context_director_latest.json, market_context_latest.json, market_issue_scout_latest.json, market_news_issue_scout_latest.json, market_regime_gate_latest.json, opendart_disclosures_latest.json, org_architecture_review_latest.json, org_improvement_guardian_latest.json, paper_trader_integrity_latest.json, positive_cohort_scout_latest.json, recommendation_aftermarket_review_latest.json, recommendation_audit_latest.json, recommendation_calibration_latest.json, recommendation_desk_lead_latest.json, recommendation_funnel_latest.json, recommendation_outcomes_latest.json, recommendations_latest.json, research_experiment_plan_latest.json, research_experiment_results_latest.json, research_org_evaluation_latest.json, sec_edgar_disclosures_latest.json, strategy_director_latest.json, strategy_lifecycle_latest.json, strategy_success_optimizer_latest.json, validation_capacity_planner_latest.json | research_org_suborg_summary_latest.json, research_queue_latest.json | experiment_spec_compiler, executive_director | 선택 정책 / active |
| executive_director | org_architecture_review_latest.json, research_org_evaluation_latest.json, research_queue_latest.json | executive_director_latest.json | 아래 수동 감사/외부 조회 | 선택 정책 / active |
