from app.main import build_org_brief, compact_fund_registry_response, compact_recommendation_response


def test_compact_recommendations_expose_research_watch_without_trade_authority():
    payload = compact_recommendation_response(
        {
            "items": [],
            "research_watch_items": [
                {
                    "symbol": "005930.KS",
                    "name": "삼성전자",
                    "action": "buy",
                    "recommendation_bucket": "approved",
                    "trade_eligible": True,
                    "score": 71,
                    "recommendation_reason": "상대강도와 실적 개선을 함께 관찰합니다.",
                    "market_regime_label": "risk_off",
                    "kis_market_context": {"flow_context": {"contexts": [{"investor": "foreign"}]}},
                    "validation_basis": {
                        "regime_fit": {"label": "defensive"},
                        "investor_flow_status": "seed_proxy",
                        "investor_flow_seed_context": {"investors": ["foreign"]},
                        "supply_close_score_adjustment_pct": 1.5,
                    },
                }
            ],
        }
    )

    assert payload["items"] == []
    assert payload["research_watch_count"] == 1
    assert payload["visible_item_count"] == 1
    assert payload["bucket_counts"]["research_watch"] == 1
    watch = payload["research_watch_items"][0]
    assert watch["action"] == "watch"
    assert watch["bucket"] == "research_watch"
    assert watch["trade_eligible"] is False
    assert watch["visibility_authority"] == "none"
    assert watch["recommendation_reason"].startswith("상대강도")
    assert watch["reason_summary"].startswith("상대강도")
    assert watch["market_regime_label"] == "risk_off"
    assert watch["validation_basis"]["regime_fit"]["label"] == "defensive"
    assert watch["validation_basis"]["investor_flow_status"] == "seed_proxy"
    assert watch["validation_basis"]["investor_flow_seed_context"]["investors"] == ["foreign"]
    assert watch["kis_market_context"]["flow_context"]["contexts"][0]["investor"] == "foreign"
    assert watch["decision_brief"]["lane"] == "research_watch"
    assert watch["decision_brief"]["authority"]["state"] == "none"
    assert payload["decision_state"]["trade_eligible_count"] == 0
    assert payload["decision_state"]["authority_state"] == "none"


def test_research_watch_invalid_price_basis_is_suppressed_with_reason():
    payload = compact_recommendation_response({
        "items": [],
        "research_watch_items": [{
            "symbol": "000810.KS",
            "trade_eligible": False,
            "last_price": 590000,
            "target_buy_price": 579000,
            "target_1": 620000,
            "stop_reference": 585000,
            "latest_price_date": "2026-08-04",
            "entry_plan": {"target_buy_price": 579000, "acceptable_entry_upper": 600000, "chase_above_price": 626000, "stop_reference": 585000},
        }],
    })
    scenario = payload["research_watch_items"][0]["decision_brief"]["price_scenario"]
    assert scenario["status"] == "invalid"
    assert "entry" not in scenario
    assert any("무효화 기준" in reason for reason in scenario["invalid_reasons"])
    reference = payload["research_watch_items"][0]["decision_brief"]["price_reference"]
    assert reference == {
        "status": "valid",
        "kind": "current_price_reference",
        "position_side": "long",
        "label": "현재 기준 참고값 · 진입·주문·손절 주문 기준 아님",
        "asof": "2026-08-04",
        "invalid_reasons": [],
        "analysis_price": 590000.0,
        "target_price": 620000.0,
        "stop_price": 585000.0,
    }


def test_reference_prices_hide_invalid_long_boundaries():
    payload = compact_recommendation_response({
        "items": [],
        "research_watch_items": [{
            "symbol": "BOUNDARY.KS",
            "last_price": 100,
            "target_buy_price": 90,
            "target_1": 100,
            "stop_reference": 100,
        }],
    })
    reference = payload["research_watch_items"][0]["decision_brief"]["price_reference"]
    assert reference["status"] == "invalid"
    assert "analysis_price" not in reference
    assert "target_price" not in reference
    assert "stop_price" not in reference
    assert len(reference["invalid_reasons"]) == 2


def test_org_brief_keeps_runtime_authority_outcome_and_queue_independent():
    # Healthy/clear requires positive aggregation evidence, not omitted fields.
    from test_status_lifecycle import report_fixture
    brief = build_org_brief(
        report_fixture(),
        {"items": [], "research_watch_items": [{}] * 13, "recommendation_surface": {"state": "abstained", "reason": "all_blocked"}},
        {},
        {"contract": {"status": "ok"}, "classified_findings": [{"class": "observe", "severity": "action", "area": "profit"}], "action_queue": [], "patch_proposals": [], "approval_required": [], "summary": {}},
        {"reviews": [{"evidence": {"value_chain_performance": {"complete_count": 461, "avg_return_pct": -4.09, "avg_excess_pct": -0.13}}}]},
        {"suborgs": {"strategy_lab": {"status": "degraded", "summary": {"validation_coverage_pct": 4.8}}}},
        {"summary": {"problem_count": 0}},
        {"gate_status": "blocked_pending_complete_replay_date_coverage", "summary": {"authoritative_validated_snapshot_count": 0}},
    )
    axes = {row["id"]: row for row in brief["axes"]}
    assert axes["runtime"]["state"] == "healthy"
    assert axes["decision_authority"]["state"] == "research_only"
    assert axes["outcome_quality"]["state"] == "negative_observed"
    assert axes["work_queue"]["state"] == "clear"
    assert len(brief["actions"]) == 0
    assert len(brief["watches"]) == 1
    assert [row["id"] for row in brief["bottlenecks"]] == ["fund_source_integrity", "negative_value_chain", "validation_coverage"]


def test_primary_recommendation_wins_over_duplicate_research_watch_symbol():
    payload = compact_recommendation_response(
        {
            "items": [{"symbol": "AAPL", "trade_eligible": True}],
            "research_watch_items": [
                {"symbol": "AAPL", "trade_eligible": True},
                {"symbol": "MSFT", "trade_eligible": True},
                {"symbol": "MSFT", "trade_eligible": True},
            ],
        }
    )

    assert [row["symbol"] for row in payload["items"]] == ["AAPL"]
    assert [row["symbol"] for row in payload["research_watch_items"]] == ["MSFT"]
    assert payload["visible_item_count"] == 2


def test_compact_registry_exposes_validating_funds_outside_admitted_league():
    payload = compact_fund_registry_response(
        {
            "funds": [],
            "all_current_funds": [
                {
                    "id": "candidate-1",
                    "admission_eligible": False,
                    "ranking_eligible": False,
                    "admission_status": "blocked_source_integrity",
                },
                {
                    "id": "admitted-elsewhere",
                    "admission_eligible": True,
                    "ranking_eligible": True,
                },
            ],
        }
    )

    assert payload["funds"] == []
    assert payload["validating_fund_count"] == 1
    assert [row["id"] for row in payload["validating_funds"]] == ["candidate-1"]
    candidate = payload["validating_funds"][0]
    assert candidate["admission_eligible"] is False
    assert candidate["ranking_eligible"] is False
    assert candidate["visibility_authority"] == "none"
    assert candidate["visibility_lane"] == "validating"
    assert payload["validating_funds_source"] == "all_current_funds_non_admitted_fallback"


def test_admitted_fund_wins_over_duplicate_validating_fund():
    payload = compact_fund_registry_response(
        {
            "funds": [{"id": "fund-1", "admission_eligible": True, "ranking_eligible": True}],
            "validating_funds": [
                {"id": "fund-1", "admission_eligible": False},
                {"id": "fund-2", "admission_eligible": True, "ranking_eligible": True},
                {"id": "fund-2", "admission_eligible": True, "ranking_eligible": True},
            ],
        }
    )

    assert [row["id"] for row in payload["funds"]] == ["fund-1"]
    assert [row["id"] for row in payload["validating_funds"]] == ["fund-2"]
    assert payload["validating_funds"][0]["admission_eligible"] is False
    assert payload["validating_funds"][0]["ranking_eligible"] is False
    assert payload["validating_funds"][0]["visibility_authority"] == "none"
