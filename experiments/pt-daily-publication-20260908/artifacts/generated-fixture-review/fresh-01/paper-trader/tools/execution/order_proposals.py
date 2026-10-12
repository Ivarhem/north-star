from __future__ import annotations

import json
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

PROPOSAL_ROOT = Path(os.getenv("KIS_ORDER_PROPOSAL_ROOT", "state/order_proposals"))
PROPOSAL_ID_RE = re.compile(r"^[a-f0-9]{16}$")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def atomic_write_private(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    fd = os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
        os.chmod(path, 0o600)
    except Exception:
        try:
            os.unlink(temp)
        except OSError:
            pass
        raise


def pending_path(proposal_id: str) -> Path:
    if not PROPOSAL_ID_RE.fullmatch(proposal_id):
        raise ValueError("invalid proposal id")
    return PROPOSAL_ROOT / "pending" / f"{proposal_id}.json"


def list_pending(action: str | None = None) -> list[dict[str, Any]]:
    now = datetime.now(timezone.utc)
    rows = []
    for path in sorted((PROPOSAL_ROOT / "pending").glob("*.json")):
        try:
            row = json.loads(path.read_text(encoding="utf-8"))
            if row.get("status") == "pending" and parse_time(str(row["expires_at"])) > now and (action is None or row.get("action") == action):
                rows.append(row)
        except Exception:
            continue
    return rows


def create_protective_sell_proposal(
    *,
    code: str,
    name: str | None,
    qty: int,
    observed_price: float,
    limit_price: int,
    stop_price: float,
    stop_loss_pct: float | None,
    pnl_rate_pct: float | None,
    ttl_seconds: int = 300,
    synthetic: bool = False,
) -> tuple[dict[str, Any], bool]:
    for row in list_pending():
        if row.get("code") == code and row.get("reason") == "protective_stop":
            return row, False
    now = datetime.now(timezone.utc)
    proposal_id = secrets.token_hex(8)
    proposal = {
        "schema": "paper_trader.order_proposal.v1",
        "proposal_id": proposal_id,
        "status": "pending",
        "created_at": now.isoformat(),
        "expires_at": (now + timedelta(seconds=max(30, int(ttl_seconds)))).isoformat(),
        "action": "sell",
        "reason": "protective_stop",
        "code": str(code),
        "name": name,
        "qty": int(qty),
        "observed_price": float(observed_price),
        "limit_price": int(limit_price),
        "stop_price": float(stop_price),
        "stop_loss_pct": stop_loss_pct,
        "pnl_rate_pct": pnl_rate_pct,
        "order_type": "limit",
        "synthetic": bool(synthetic),
        "approval_required": False,
        "execution_policy": "automatic_protective_sell",
        "auto_retry": False,
    }
    atomic_write_private(pending_path(proposal_id), proposal)
    return proposal, True


def create_approved_buy_proposal(
    *, code: str, qty: int, limit_price: int, reference_price: float,
    ttl_seconds: int = 300, synthetic: bool = False,
) -> tuple[dict[str, Any], bool]:
    if not re.fullmatch(r"\d{6}", str(code)):
        raise ValueError("buy code must be six digits")
    if int(qty) <= 0 or int(limit_price) <= 0 or float(reference_price) <= 0:
        raise ValueError("invalid buy quantity or price")
    for row in list_pending("buy"):
        if row.get("code") == code:
            return row, False
    now = datetime.now(timezone.utc)
    proposal_id = secrets.token_hex(8)
    proposal = {
        "schema": "kis_order_gateway.order_proposal.v1",
        "proposal_id": proposal_id,
        "status": "pending",
        "created_at": now.isoformat(),
        "expires_at": (now + timedelta(seconds=max(30, int(ttl_seconds)))).isoformat(),
        "action": "buy",
        "reason": "telegram_approved_entry",
        "code": str(code),
        "qty": int(qty),
        "reference_price": float(reference_price),
        "limit_price": int(limit_price),
        "order_type": "limit",
        "synthetic": bool(synthetic),
        "approval_required": True,
        "execution_policy": "telegram_two_step_approval",
        "auto_retry": False,
    }
    atomic_write_private(pending_path(proposal_id), proposal)
    return proposal, True


def move_proposal(proposal: dict[str, Any], status: str, updates: dict[str, Any] | None = None, *, source_status: str = "pending") -> dict[str, Any]:
    proposal_id = str(proposal["proposal_id"])
    proposal = dict(proposal)
    proposal.update(updates or {})
    proposal["status"] = status
    proposal["updated_at"] = utc_now()
    destination = PROPOSAL_ROOT / status / f"{proposal_id}.json"
    atomic_write_private(destination, proposal)
    source = PROPOSAL_ROOT / source_status / f"{proposal_id}.json"
    if source.exists():
        source.unlink()
    return proposal
