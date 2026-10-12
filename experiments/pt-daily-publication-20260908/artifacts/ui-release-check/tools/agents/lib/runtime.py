from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tools.agents.lib.agent_contract import write_json_shared


ROOT = Path(__file__).resolve().parents[3]


def artifact_key_from_path(path: str | Path) -> str:
    return Path(path).name.removesuffix(".json")


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _mtime(path: Path) -> float | None:
    try:
        return path.stat().st_mtime if path.exists() else None
    except Exception:
        return None


def _db_payload_fresh_enough(payload: dict[str, Any], mirrors: list[Path]) -> bool:
    try:
        raw = payload.get("_db_updated_at")
        if not raw:
            return True
        db_updated = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        if db_updated.tzinfo is None:
            db_updated = db_updated.replace(tzinfo=timezone.utc)
        newest_mirror = max([m for m in (_mtime(path) for path in mirrors) if m is not None], default=None)
        if newest_mirror is None:
            return True
        return db_updated.timestamp() >= newest_mirror
    except Exception:
        return True


def read_json(path: str | Path, default: dict[str, Any] | None = None) -> dict[str, Any]:
    target = Path(path)
    key = artifact_key_from_path(target)
    runtime_paths: list[Path] = []
    if target.is_absolute() and target.parts[:2] == ("/", "tmp"):
        runtime_paths.extend([target, ROOT / "state" / "latest" / target.name, ROOT / "static" / target.name])
    elif not target.is_absolute():
        runtime_paths.extend([target, ROOT / "state" / "latest" / target.name, ROOT / "static" / target.name])
    else:
        runtime_paths.append(target)
    try:
        from app.database import latest_artifact

        db_payload = latest_artifact(key)
        if db_payload is not None and _db_payload_fresh_enough(db_payload, runtime_paths):
            return db_payload
    except Exception:
        db_payload = None
    for fallback in runtime_paths:
        if not fallback.exists():
            continue
        try:
            data = json.loads(fallback.read_text(encoding="utf-8"))
            if fallback.name == target.name and "static" in fallback.parts and isinstance(data, dict):
                data = dict(data)
                data.setdefault("_artifact_warning", {"type": "static_fallback", "path": str(fallback)})
            return data
        except Exception:
            continue
    if 'db_payload' in locals() and db_payload is not None:
        return db_payload
    return {} if default is None else default



def write_json(path: str | Path, payload: dict[str, Any], *, mirror_file: bool = True) -> None:
    try:
        from app.database import save_latest_artifact

        save_latest_artifact(
            artifact_key_from_path(path),
            payload,
            artifact_path=str(path),
            status=payload.get("status") if isinstance(payload, dict) else None,
            summary=str(payload.get("summary") or "")[:1000] if isinstance(payload, dict) else None,
        )
    except Exception:
        pass
    if mirror_file:
        write_json_shared(path, payload)

def write_json_and_static(path: str | Path, payload: dict[str, Any]) -> None:
    try:
        from app.database import save_latest_artifact

        save_latest_artifact(
            artifact_key_from_path(path),
            payload,
            artifact_path=str(path),
            status=payload.get("status") if isinstance(payload, dict) else None,
            summary=str(payload.get("summary") or "")[:1000] if isinstance(payload, dict) else None,
        )
    except Exception:
        pass
    write_json_shared(path, payload)
    static_path = ROOT / "static" / Path(path).name
    try:
        write_json_shared(static_path, payload)
    except Exception:
        pass
    state_latest_path = ROOT / "state" / "latest" / Path(path).name
    if Path(path) != state_latest_path:
        try:
            write_json_shared(state_latest_path, payload)
        except Exception:
            pass
