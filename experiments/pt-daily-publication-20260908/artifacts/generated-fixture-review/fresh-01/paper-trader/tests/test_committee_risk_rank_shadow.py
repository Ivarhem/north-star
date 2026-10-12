import sqlite3

from tools.agents.committee_performance_ledger_agent import nearest_prior_recommendation
from tools.agents.investment_committee_agent import (
    DEFAULT_WEIGHTS,
    attach_committee_shadow_ranks,
    synthesize,
    trade_gate,
)
from tools.agents.lib.recommendation_history_payload import encode_recommendation_payload


def _item(symbol, score, upstream_rank, blockers=None, risk_decision="pass"):
    synthesis={"score":score,"decision":"committee_support","risk_gate":{"decision":risk_decision}}
    item={
        "symbol":symbol,
        "fund_recommendation_consensus":{"rank":upstream_rank},
        "investment_committee":{"synthesis":synthesis},
        "trade_gate":{"blockers":blockers or []},
    }
    return item


def test_committee_shadow_ranks_only_risk_gate_survivors():
    items=[_item("A",55,1),_item("B",80,2),_item("C",95,3,["disclosure_risk_gate"])]
    summary=attach_committee_shadow_ranks(items)
    assert summary["ordered_symbols"] == ["B","A"]
    assert items[1]["committee_shadow"]["committee_rank"] == 1
    assert items[1]["committee_shadow"]["rank_delta"] == 1
    assert items[2]["committee_shadow"]["committee_rank"] is None
    assert summary["promotion_enabled"] is False


def test_tail_risk_stays_a_promotion_blocker_but_can_be_shadow_ranked():
    item=_item("A",70,1,["tail_risk_guard"])
    summary=attach_committee_shadow_ranks([item])
    assert summary["risk_gate_survivor_count"] == 1
    assert item["committee_shadow"]["committee_rank"] == 1
    assert item["committee_shadow"]["promotion_blockers"] == ["tail_risk_guard"]


def test_trade_gate_never_promotes_committee_support():
    row={"score":90,"validation_basis":{"positive_symbol_edge_count":1,"symbol_validation_sample_count":20}}
    synthesis={
        "decision":"committee_support",
        "score":90,
        "research_committee":{"decision":"support","score":90},
        "risk_gate":{"decision":"pass","hard_risk":False},
    }
    gate=trade_gate(row,synthesis)
    assert gate["trade_eligible"] is False
    assert gate["recommendation_bucket"] == "research_watch"
    assert gate["committee_promotion_enabled"] is False


def test_fund_primary_candidate_is_not_forced_to_research_support():
    agents=["upside_hunter","risk_guardian","evidence_skeptic","balanced_allocator","regime_specialist","research_advocate"]
    opinions=[{"agent":agent,"label":agent,"score":20,"opinion":"oppose","active":True} for agent in agents]
    row={
        "symbol":"TEST",
        "score":10,
        "validation_basis":{"fund_consensus_review_candidate":True},
        "event_thesis_context":{"matched":False,"theses":[]},
    }
    result=synthesize(row,opinions,DEFAULT_WEIGHTS)
    assert result["fund_primary_candidate"] is True
    assert result["risk_gate"]["decision"] == "pass"
    assert result["decision"] in {"watch","reject"}


def test_nearest_prior_recommendation_decodes_compressed_payload():
    conn=sqlite3.connect(":memory:")
    conn.row_factory=sqlite3.Row
    conn.execute("CREATE TABLE recommendation_history (symbol TEXT, run_at TEXT, payload_json TEXT)")
    payload={"target_1":123,"stop_reference":91,"padding":"x"*1000}
    conn.execute(
        "INSERT INTO recommendation_history VALUES (?,?,?)",
        ("A","2026-07-20T00:00:00+00:00",encode_recommendation_payload(payload)),
    )
    got=nearest_prior_recommendation(conn,"A","2026-07-20T00:00:30+00:00")
    assert got["target_1"] == 123
    assert got["stop_reference"] == 91
    assert got["source_recommendation_run_at"] == "2026-07-20T00:00:00+00:00"
