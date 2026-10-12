from __future__ import annotations

import base64
import json
import zlib
from typing import Any

PREFIX = "zlib+base64:"

def encode_recommendation_payload(payload: dict[str, Any]) -> str:
    """Serialize recommendation_history payloads with backward-compatible compression."""
    raw = json.dumps(payload or {}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    compressed = base64.b64encode(zlib.compress(raw.encode("utf-8"), level=6)).decode("ascii")
    encoded = f"{PREFIX}{compressed}"
    # Keep tiny/debug payloads human-readable when compression does not pay for itself.
    return encoded if len(encoded) < len(raw) else raw

def decode_recommendation_payload(text: str | bytes | None) -> dict[str, Any]:
    if text is None:
        return {}
    if isinstance(text, bytes):
        text = text.decode("utf-8", errors="replace")
    text = str(text)
    try:
        if text.startswith(PREFIX):
            data = base64.b64decode(text[len(PREFIX):])
            return json.loads(zlib.decompress(data).decode("utf-8")) or {}
        return json.loads(text or "{}") or {}
    except Exception:
        return {}

def recommendation_payload_storage_stats(payload: dict[str, Any]) -> dict[str, Any]:
    raw = json.dumps(payload or {}, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    encoded = encode_recommendation_payload(payload).encode("utf-8")
    return {
        "raw_bytes": len(raw),
        "stored_bytes": len(encoded),
        "compressed": encoded.startswith(PREFIX.encode("ascii")),
        "compression_ratio": round(len(encoded) / len(raw), 4) if raw else 1.0,
    }
