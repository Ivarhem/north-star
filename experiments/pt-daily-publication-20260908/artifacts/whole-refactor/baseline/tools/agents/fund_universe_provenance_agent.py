#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.fund_universe_provenance import (
    DEFAULT_DB_PATH,
    store_summary,
)
from tools.agents.lib.runtime import write_json_and_static


def _latest_ingestion_status() -> dict:
    path = Path("/tmp/krx_pit_universe_ingestion_latest.json")
    try:
        packet = json.loads(path.read_text(encoding="utf-8"))
        summary = packet.get("summary") if isinstance(packet.get("summary"), dict) else {}
        return {
            "status": packet.get("status"),
            "covered_date_count": summary.get("covered_date_count"),
            "required_date_count": summary.get("required_date_count"),
            "remaining_date_count": summary.get("remaining_date_count"),
            "estimated_runs_remaining": summary.get("estimated_runs_remaining"),
            "credential_configured": summary.get("credential_configured"),
        }
    except Exception:
        return {"status": "not_run"}


def main() -> None:
    ap = argparse.ArgumentParser(description="Authoritative dated fund-universe provenance status/import agent")
    ap.add_argument("--import-json", default="", help="Deprecated fail-closed path; use krx_pit_universe_ingestion_agent.py for evidence-backed imports")
    ap.add_argument("--db-path", default=str(DEFAULT_DB_PATH))
    ap.add_argument("--output", default="/tmp/fund_universe_provenance_latest.json")
    args = ap.parse_args()

    imported = []
    errors = []
    if args.import_json:
        errors.append("legacy_import_disabled:use_evidence_backed_krx_pit_universe_ingestion_agent")

    summary = store_summary(args.db_path)
    ingestion = _latest_ingestion_status()
    has_authoritative = bool(summary["authoritative_validated_snapshot_count"])
    data_status = "authoritative_rows_available" if has_authoritative else "no_authoritative_historical_rows"
    warnings = list(errors)
    if not has_authoritative:
        warnings.append("official_historical_universe_source_not_ingested")
    status = "degraded" if errors else "ok"
    packet = {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "mode": "fund_universe_point_in_time_provenance",
        "real_trading": False,
        "authority": "paper_only_provenance_no_orders_no_gate_override",
        "approval_status": "approved_to_implement",
        "data_status": data_status,
        "gate_status": "blocked_pending_complete_replay_date_coverage",
        "application_status": "pending_ingestion_validation" if not has_authoritative else "ingestion_started_pending_coverage_validation",
        "ingestion": ingestion,
        "source_policy": {
            "authoritative_sources": ["krx_openapi_daily_trade", "krx_official_listing_history_export"],
            "official_hosts": ["data-dbg.krx.co.kr", "data.krx.co.kr", "openapi.krx.co.kr"],
            "coverage": "exact validated authoritative snapshot required for every replay date",
            "current_observations": "audit_only_never_historical_authority",
        },
        "imported": imported,
        "summary": {**summary, "imported_count": len(imported), "error_count": len(errors), "ingestion": ingestion},
        "warnings": warnings,
        "next_actions": [
            "Ingest official dated KRX membership snapshots; keep fund recommendation and admission gates blocked until replay-date coverage is complete."
        ],
    }
    # Missing source rows are a truthful gate state, not an agent execution
    # failure. Only malformed/failed imports degrade the agent contract.
    attach_contract(
        packet,
        "fund_universe_provenance_agent",
        status=status,
        outputs={"authoritative_snapshot_count": summary["authoritative_validated_snapshot_count"], "imported_count": len(imported)},
        metrics=packet["summary"],
        warnings=warnings,
        next_actions=packet["next_actions"],
    )
    write_json_and_static(args.output, packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))
    if errors:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
