from __future__ import annotations
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from tools.agents.lib.writer_receipts import recorded_write


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def generation_identity() -> dict[str, Any]:
    """Only call while creating a NEW generation, never when loading old output."""
    cycle, stage = os.environ.get('PT_PIPELINE_RUN_ID'), os.environ.get('PT_STAGE_RUN_ID')
    if not cycle or not stage:
        return {}
    for value in (cycle, stage):
        try:
            if datetime.fromisoformat(value.replace('Z', '+00:00')).tzinfo is None:
                return {}
        except ValueError:
            return {}
    return {'pipeline_run_id': cycle, 'stage_run_id': stage}


def stage_outcome(returncode, contracts, *, executed=True) -> dict:
    """Additive semantics; legacy stage.status stays available to old consumers."""
    states = list(dict.fromkeys(str(s) for s in contracts if s))
    semantic = next((s for s in ('failed', 'error', 'blocked', 'partial', 'degraded', 'needs_attention', 'watch') if s in states),
                    'ok' if states and all(s == 'ok' for s in states) else 'unknown')
    return {'process_status': ('succeeded' if returncode == 0 else 'failed') if executed else 'not_executed',
            'semantic_status': semantic if executed else 'not_evaluated', 'executed': executed}


def contract(agent: str, status: str = "ok", inputs: dict[str, Any] | None = None, outputs: dict[str, Any] | None = None, warnings: list[str] | None = None, next_actions: list[str] | None = None, metrics: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "schema": "paper_trader.agent_contract.v1",
        "agent": agent,
        "status": status,
        "run_at": utc_now(),
        "inputs": inputs or {},
        "outputs": outputs or {},
        "metrics": metrics or {},
        "warnings": warnings or [],
        "next_actions": next_actions or [],
    }


def artifact_key_from_path(path: str | Path) -> str:
    return Path(path).name.removesuffix(".json")


def write_json_shared(path: str | Path, payload: dict[str, Any]) -> None:
    """Write JSON artifacts in DB first, with file mirrors for compatibility."""
    try:
        from app.database import save_latest_artifact

        payload_dict = payload if isinstance(payload, dict) else {}
        save_latest_artifact(
            artifact_key_from_path(path),
            payload,
            artifact_path=str(path),
            status=payload_dict.get("status") or (payload_dict.get("contract") or {}).get("status") if isinstance(payload_dict.get("contract"), dict) else payload_dict.get("status"),
            summary=str(payload_dict.get("summary") or "")[:1000],
        )
    except Exception:
        pass
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(payload, ensure_ascii=False, indent=2)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(data)
        os.chmod(tmp_name, 0o666)
        with recorded_write(target):
            os.replace(tmp_name, target)
            tmp_name = ""
            try:
                os.chmod(target, 0o666)
            except PermissionError:
                pass
    finally:
        if tmp_name:
            try:
                os.unlink(tmp_name)
            except FileNotFoundError:
                pass


def write_contract(path: str | Path, payload: dict[str, Any]) -> None:
    write_json_shared(path, payload)


def attach_contract(packet: dict[str, Any], agent: str, status: str = "ok", inputs: dict[str, Any] | None = None, outputs: dict[str, Any] | None = None, warnings: list[str] | None = None, next_actions: list[str] | None = None, metrics: dict[str, Any] | None = None) -> dict[str, Any]:
    merged_outputs={"packet_keys": sorted(packet.keys())}
    if outputs:
        merged_outputs.update(outputs)
    packet["contract"] = contract(agent, status=status, inputs=inputs, outputs=merged_outputs, warnings=warnings, next_actions=next_actions, metrics=metrics)
    return packet
