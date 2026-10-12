#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.agents.lib.runtime import write_json_and_static

LEDGER = ROOT / "state" / "improvement" / "org_improvement_ledger.json"
LATEST = Path("/tmp/org_improvement_ledger_latest.json")
TRANSITIONS = {
    "observing": {"review_due", "closed"},
    "evaluating": {"review_due", "proposed", "closed"},
    "review_due": {"accepted", "rejected", "closed"},
    "proposed": {"accepted", "rejected", "superseded"},
    "approval_required": {"accepted", "rejected"},
    "accepted": {"running", "rejected"},
    "running": {"evaluated"},
    "evaluated": {"applied", "rejected", "closed"},
    "applied": {"rolled_back"},
}
RECEIPT_ONLY_STATES = {"accepted", "running", "evaluated", "applied", "rolled_back"}


def valid_transition(current: str, target: str, approval_ref: str | None = None) -> tuple[bool, str | None]:
    if target not in TRANSITIONS.get(current, set()):
        return False, f"invalid transition: {current} -> {target}"
    if current == "approval_required" and target == "accepted" and not approval_ref:
        return False, "approval_ref is required to accept an approval_required item"
    return True, None


def valid_manual_transition(current: str, target: str, approval_ref: str | None = None) -> tuple[bool, str | None]:
    ok, error = valid_transition(current, target, approval_ref)
    if not ok:
        return ok, error
    if target in RECEIPT_ONLY_STATES:
        return False, f"{target} requires an evidence-gated v2 receipt"
    return True, None


def load_ledger() -> dict:
    if not LEDGER.exists():
        raise SystemExit(f"ledger not found: {LEDGER}")
    return json.loads(LEDGER.read_text(encoding="utf-8"))


def refreshed_summary(existing: dict, items: list[dict]) -> dict:
    counts: dict[str, int] = {}
    for row in items:
        state = row.get("state") or "unknown"
        counts[state] = counts.get(state, 0) + 1
    return {
        **existing,
        "item_count": len(items),
        "state_counts": counts,
        "review_due_count": counts.get("review_due", 0),
        "internal_review_count": counts.get("review_due", 0) + counts.get("proposed", 0),
        "proposed_count": counts.get("proposed", 0),
        "auto_eligible_count": sum(
            1 for row in items
            if (row.get("autonomy") or {}).get("decision") == "auto_eligible"
            and row.get("state") in {"proposed", "review_due"}
        ),
        "approval_required_count": counts.get("approval_required", 0),
        "awaiting_user_approval_count": counts.get("approval_required", 0),
        "observing_count": counts.get("observing", 0),
        "evaluating_count": counts.get("evaluating", 0),
    }


def write_atomic(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Record an explicit improvement-ledger state transition; does not apply policy or trading changes.")
    parser.add_argument("--id", required=True)
    parser.add_argument("--state", required=True)
    parser.add_argument("--actor", required=True)
    parser.add_argument("--note", required=True)
    parser.add_argument("--approval-ref")
    parser.add_argument("--evidence-json", default="{}")
    args = parser.parse_args()

    ledger = load_ledger()
    item = next((row for row in ledger.get("items") or [] if row.get("id") == args.id), None)
    if not item:
        raise SystemExit(f"improvement item not found: {args.id}")
    ok, error = valid_manual_transition(str(item.get("state") or ""), args.state, args.approval_ref)
    if not ok:
        raise SystemExit(error)
    try:
        evidence = json.loads(args.evidence_json)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"invalid evidence JSON: {exc}") from exc
    now = datetime.now(timezone.utc).isoformat()
    transition = {"at": now, "from": item.get("state"), "to": args.state, "actor": args.actor, "note": args.note, "approval_ref": args.approval_ref, "evidence": evidence}
    item.setdefault("transition_history", []).append(transition)
    item["state"] = args.state
    item["updated_at"] = now
    item["last_transition"] = transition
    if args.state in {"applied", "rejected", "closed", "superseded", "rolled_back"}:
        item["closed_at"] = now
    items = ledger.get("items") or []
    summary = refreshed_summary(ledger.get("summary") or {}, items)
    counts = summary["state_counts"]
    ledger["run_at"] = now
    ledger["summary"] = summary
    if ledger.get("contract"):
        ledger["contract"]["status"] = "watch" if counts.get("review_due") or counts.get("proposed") or counts.get("approval_required") else "ok"
        ledger["contract"]["metrics"] = ledger["summary"]
    write_atomic(LEDGER, ledger)
    write_json_and_static(LATEST, ledger)
    print(json.dumps({"ok": True, "id": args.id, "state": args.state, "transition": transition}, ensure_ascii=False))


if __name__ == "__main__":
    main()
