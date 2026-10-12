#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import write_json, write_json_and_static
from tools.agents.recommendation_agent import kis_context_summary, kis_market_context_for_symbol

CONTEXT_SUBPROCESS_TIMEOUT_SECONDS = 25


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_json(path: str | Path) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return {}


def kr_symbols(packet: dict) -> list[str]:
    symbols: list[str] = []
    for item in packet.get("items") or []:
        symbol = str(item.get("symbol") or "").upper()
        if symbol.endswith((".KS", ".KQ")) and symbol not in symbols:
            symbols.append(symbol)
    return symbols


def run_context_agent(script: str, symbols: list[str], timeout: int) -> dict:
    if not symbols:
        return {"script": script, "returncode": 0, "skipped": True, "reason": "no_kr_recommendation_symbols"}
    cmd = [sys.executable, str(ROOT / "tools" / "agents" / script), "--symbols", ",".join(symbols)]
    try:
        proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        return {
            "script": script,
            "returncode": 124,
            "timed_out": True,
            "timeout_seconds": timeout,
            "stdout_tail": (exc.stdout or "")[-1200:] if isinstance(exc.stdout, str) else "",
            "stderr_tail": (exc.stderr or "")[-1200:] if isinstance(exc.stderr, str) else "",
        }
    return {"script": script, "returncode": proc.returncode, "stdout_tail": proc.stdout[-1200:], "stderr_tail": proc.stderr[-1200:]}


def has_kis_payload(context: dict) -> bool:
    quote = context.get("quote_reference") or {}
    flow = context.get("flow_context") or {}
    risk = context.get("risk_context") or {}
    opinion = context.get("sellside_opinion") or {}
    return bool(quote.get("reference_close") or (flow.get("contexts") or []) or (risk.get("contexts") or []) or (opinion.get("opinions") or []))


def enrich_recommendations(packet: dict, symbols: list[str]) -> dict:
    enriched = quote_covered = flow_covered = risk_covered = opinion_covered = 0
    for item in packet.get("items") or []:
        symbol = str(item.get("symbol") or "").upper()
        if symbol not in symbols:
            continue
        context = kis_market_context_for_symbol(symbol)
        item["kis_market_context"] = context
        if has_kis_payload(context):
            enriched += 1
        if (context.get("quote_reference") or {}).get("reference_close"):
            quote_covered += 1
        if (context.get("flow_context") or {}).get("contexts"):
            flow_covered += 1
        if (context.get("risk_context") or {}).get("contexts"):
            risk_covered += 1
        if (context.get("sellside_opinion") or {}).get("opinions"):
            opinion_covered += 1
        reasons = item.setdefault("reasons", [])
        for note in kis_context_summary(context)[:2]:
            if note not in reasons:
                reasons.append(note)
        risk_notes = item.setdefault("risk_notes", [])
        if context.get("risk_context") and "KIS 리스크 context는 caution/tail-risk guard 전용" not in risk_notes:
            risk_notes.append("KIS 리스크 context는 caution/tail-risk guard 전용")
    coverage = {
        "kr_symbol_count": len(symbols),
        "enriched_count": enriched,
        "quote_reference_count": quote_covered,
        "flow_context_count": flow_covered,
        "risk_context_count": risk_covered,
        "sellside_opinion_count": opinion_covered,
        "quote_reference_coverage_pct": round((quote_covered / len(symbols)) * 100, 2) if symbols else 0.0,
    }
    packet["kis_coverage_summary"] = coverage
    warnings = list(packet.get("warnings") or [])
    if symbols and quote_covered == 0:
        warnings.append("kis_recommendation_quote_coverage_zero: current KR recommendations have no KIS quote_reference context")
    packet["warnings"] = list(dict.fromkeys(warnings))
    return coverage


def update_status(packet: dict, coverage: dict) -> None:
    status_path = Path("/tmp/recommendations_status_latest.json")
    status = read_json(status_path)
    if not status:
        return
    status["kis_coverage_summary"] = coverage
    top_by_symbol = {row.get("symbol"): row for row in status.get("top_items") or [] if isinstance(row, dict)}
    for item in packet.get("items") or []:
        row = top_by_symbol.get(item.get("symbol"))
        if row is not None:
            row["kis_has_quote_reference"] = bool(((item.get("kis_market_context") or {}).get("quote_reference") or {}).get("reference_close"))
    write_json_and_static(status_path, status)


def main() -> None:
    ap = argparse.ArgumentParser(description="Refresh KIS read-only context for the current recommendation surface and attach coverage metadata.")
    ap.add_argument("--recommendations", default="/tmp/recommendations_latest.json")
    ap.add_argument(
        "--timeout",
        type=int,
        default=CONTEXT_SUBPROCESS_TIMEOUT_SECONDS,
        help="Per KIS context subprocess timeout. Four calls run sequentially; keep this below the pipeline stage timeout.",
    )
    args = ap.parse_args()
    packet = read_json(args.recommendations)
    symbols = kr_symbols(packet)
    commands = []
    for script in ("kis_quote_reference_agent.py", "kis_flow_context_agent.py", "kis_sellside_opinion_agent.py", "kis_risk_context_agent.py"):
        commands.append(run_context_agent(script, symbols, args.timeout))
    coverage = enrich_recommendations(packet, symbols)
    packet["kis_enriched_at"] = utc_now()
    write_json_and_static(args.recommendations, packet)
    update_status(packet, coverage)
    failed = [c for c in commands if c.get("returncode") not in (0, None)]
    warnings = [f"{c.get('script')} exited {c.get('returncode')}" for c in failed]
    if symbols and coverage.get("quote_reference_count") == 0:
        warnings.append("current KR recommendation KIS quote coverage is 0%")
    report = {"run_at": utc_now(), "mode": "kis_recommendation_enrichment", "real_trading": False, "authority": "read_only_recommendation_context_enrichment_no_orders_no_score_boost", "symbols": symbols, "commands": commands, "summary": coverage, "warnings": warnings}
    attach_contract(report, "kis_recommendation_enrichment", status="degraded" if warnings else "ok", outputs=coverage, metrics=coverage, warnings=warnings, next_actions=["Keep KIS as read-only supporting evidence; do not use coverage as buy authority."])
    write_json("/tmp/kis_recommendation_enrichment_latest.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
