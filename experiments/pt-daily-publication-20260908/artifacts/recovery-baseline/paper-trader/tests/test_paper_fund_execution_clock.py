import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "paper_fund_price_replay_agent",
    ROOT / "tools/agents/paper_fund_price_replay_agent.py",
)
replay = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(replay)


def fund(style="volume_surge"):
    return {"style": style, "target_pct": 8.0, "stop_pct": -6.0}


def signal(date="2026-07-27", close=100.0):
    return {
        "symbol": "TEST.KS",
        "date": date,
        "close": close,
        "score": 80.0,
        "reason": ["test"],
        "metrics": {"r5": 0.0, "vol_ratio": 1.0},
    }


def test_signal_clock_never_executes_current_bar_signal():
    clock = {}
    day_one = {"volume_surge": {"TEST.KS": signal()}}
    day_two = {"volume_surge": {"TEST.KS": signal("2026-07-28", 110.0)}}

    assert replay.advance_signal_clock(clock, day_one) == {}
    assert replay.advance_signal_clock(clock, day_two) == day_one


def test_entry_plan_uses_signal_close_and_next_session_limit_touch():
    sig = signal(close=100.0)
    next_bar = {
        "date": "2026-07-28",
        "open": 101.0,
        "high": 103.0,
        "low": 99.0,
        "close": 102.0,
    }

    px, plan, reason = replay.planned_entry_price(fund(), sig, next_bar)

    assert px == 99.65
    assert plan["basis_close"] == 100.0
    assert plan["signal_date"] == "2026-07-27"
    assert plan["execution_date"] == "2026-07-28"
    assert reason == "entry_plan_next_session_target_touch"


def test_momentum_fallback_uses_next_open_not_next_close():
    sig = signal(close=100.0)
    next_bar = {
        "date": "2026-07-28",
        "open": 103.0,
        "high": 108.0,
        "low": 102.0,
        "close": 107.0,
    }

    px, _, reason = replay.planned_entry_price(fund(), sig, next_bar)

    assert px == 103.0
    assert reason == "entry_plan_next_session_momentum_open"


def test_both_touched_is_always_stop_first_for_momentum():
    pos = {
        "entry_price": 100.0,
        "stop": 95.0,
        "target": 110.0,
        "strategy_role": "issue_momentum_breakout",
    }
    bar = {"open": 100.0, "high": 115.0, "low": 90.0, "close": 114.0}

    assert replay.choose_exit_price(pos, bar) == (
        95.0,
        "stop_hit_intraday_both_touched_conservative",
    )


def test_evolved_children_do_not_inherit_parent_runtime_attribution():
    child = replay.child_seed_state(
        {
            "style": "volume_surge",
            "trade_attribution": {"total": {"sell_count": 99}},
            "convex_sizing_state": {"role": 2.0},
            "_entry_feasibility_skip_reasons": {"future_data": 1},
        }
    )

    assert child == {"style": "volume_surge"}


def test_empty_legacy_attribution_is_rebuilt_on_first_sell():
    fund_row = {"id": "child", "style": "volume_surge", "trade_attribution": {}}
    position = {"entry_date": "2026-07-27", "strategy_role": "volume_breakout"}

    replay.record_trade_attribution(
        fund_row,
        "2026-07-28",
        "TEST.KS",
        position,
        1,
        100.0,
        80.0,
        1100.0,
        1000.0,
        "target",
    )

    assert fund_row["trade_attribution"]["total"]["sell_count"] == 1


def test_replay_filters_kr_signals_by_exact_pit_membership_when_coverage_passes():
    source = (ROOT / "tools/agents/paper_fund_price_replay_agent.py").read_text(encoding="utf-8")
    assert "pit_universe_coverage=coverage_for_dates(dates, market='KR')" in source
    assert "sym not in (pit_membership_by_date.get(date) or set())" in source
    assert "historical_universe_membership_point_in_time':bool(pit_universe_coverage.get('passed'))" in source
