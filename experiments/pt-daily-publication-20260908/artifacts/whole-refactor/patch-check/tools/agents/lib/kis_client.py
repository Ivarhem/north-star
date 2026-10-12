from __future__ import annotations

import json
import os
import time
import threading
import tempfile
import urllib.parse
import urllib.request
import urllib.error
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

TOKEN_CACHE = Path(os.getenv("KIS_TOKEN_CACHE", "/tmp/paper_trader_kis_token.json"))
_RATE_LOCK = threading.Lock()
_LAST_REQUEST_AT = 0.0


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def write_token_cache(payload: dict[str, Any]) -> None:
    TOKEN_CACHE.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{TOKEN_CACHE.name}.", dir=TOKEN_CACHE.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, TOKEN_CACHE)
        os.chmod(TOKEN_CACHE, 0o600)
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


@dataclass(frozen=True)
class KisSettings:
    enabled: bool
    app_key: str | None
    app_secret: str | None
    access_token: str | None
    base_url: str
    trading_enabled: bool
    account_cano: str | None = None
    account_product_code: str | None = None

    @property
    def configured(self) -> bool:
        return bool(self.enabled and ((self.app_key and self.app_secret) or self.access_token))


def get_kis_settings() -> KisSettings:
    return KisSettings(
        enabled=env_bool("KIS_ENABLE_READONLY", False),
        app_key=os.getenv("KIS_APP_KEY"),
        app_secret=os.getenv("KIS_APP_SECRET"),
        access_token=os.getenv("KIS_ACCESS_TOKEN"),
        base_url=os.getenv("KIS_BASE_URL", "https://openapi.koreainvestment.com:9443").rstrip("/"),
        trading_enabled=env_bool("KIS_ENABLE_TRADING", False),
        account_cano=os.getenv("KIS_ACCOUNT_CANO") or os.getenv("KIS_ACCOUNT_NO"),
        account_product_code=os.getenv("KIS_ACCOUNT_PRODUCT_CODE"),
    )


class KisClient:
    def __init__(self, settings: KisSettings | None = None) -> None:
        self.settings = settings or get_kis_settings()

    def disabled_packet(self) -> dict[str, Any]:
        reason = "KIS_ENABLE_READONLY is not true" if not self.settings.enabled else "KIS_ACCESS_TOKEN or KIS_APP_KEY/KIS_APP_SECRET missing"
        return {
            "provider": "korea_investment_openapi",
            "enabled": self.settings.enabled,
            "configured": self.settings.configured,
            "real_trading": False,
            "status": "disabled",
            "reason": reason,
        }

    def _respect_rate_limit(self) -> None:
        global _LAST_REQUEST_AT
        min_interval = float(os.getenv("KIS_MIN_REQUEST_INTERVAL_SECONDS", "0.34"))
        with _RATE_LOCK:
            now = time.monotonic()
            wait = min_interval - (now - _LAST_REQUEST_AT)
            if wait > 0:
                time.sleep(wait)
            _LAST_REQUEST_AT = time.monotonic()

    def _request_json(self, method: str, path: str, headers: dict[str, str] | None = None, body: dict | None = None, query: dict | None = None, timeout: int = 12) -> dict:
        method_upper = method.upper()
        retry_count = int(os.getenv("KIS_HTTP_GET_RETRIES", "2")) if method_upper == "GET" else 0
        last_error: urllib.error.HTTPError | None = None
        for attempt in range(retry_count + 1):
            self._respect_rate_limit()
            request_path = path if path.startswith("/") else "/" + path
            url = self.settings.base_url + request_path
            if query:
                url += "?" + urllib.parse.urlencode({k: v for k, v in query.items() if v is not None})
            data = None if body is None else json.dumps(body).encode("utf-8")
            req = urllib.request.Request(url, data=data, method=method_upper)
            req.add_header("content-type", "application/json; charset=utf-8")
            for key, value in (headers or {}).items():
                req.add_header(key, str(value))
            try:
                raw = urllib.request.urlopen(req, timeout=timeout).read()
                return json.loads(raw.decode("utf-8"))
            except urllib.error.HTTPError as exc:
                last_error = exc
                if method_upper != "GET" or exc.code < 500 or attempt >= retry_count:
                    raise
                time.sleep(min(2.0, 0.5 * (attempt + 1)))
        if last_error is not None:
            raise last_error
        raise RuntimeError("KIS request failed without response")

    def token(self) -> str:
        if not self.settings.configured:
            raise RuntimeError(self.disabled_packet()["reason"])
        if self.settings.access_token:
            return str(self.settings.access_token)
        if TOKEN_CACHE.exists():
            try:
                cached = json.loads(TOKEN_CACHE.read_text())
                if cached.get("access_token") and float(cached.get("expires_at_epoch") or 0) > time.time() + 120:
                    return str(cached["access_token"])
            except Exception:
                pass
        payload = {
            "grant_type": "client_credentials",
            "appkey": self.settings.app_key,
            "appsecret": self.settings.app_secret,
        }
        data = self._request_json("POST", "/oauth2/tokenP", body=payload, timeout=15)
        token = data.get("access_token")
        if not token:
            raise RuntimeError(f"KIS token response missing access_token: {data}")
        expires_in = int(data.get("expires_in") or 86400)
        write_token_cache({"access_token": token, "expires_at_epoch": time.time() + expires_in, "issued_at": utc_now()})
        return str(token)

    def get(self, path: str, tr_id: str, query: dict[str, Any], timeout: int = 12) -> dict:
        token = self.token()
        return self._request_json(
            "GET",
            path,
            headers={
                "authorization": f"Bearer {token}",
                "appkey": self.settings.app_key or "",
                "appsecret": self.settings.app_secret or "",
                "tr_id": tr_id,
                "custtype": "P",
            },
            query=query,
            timeout=timeout,
        )

    def post(self, path: str, tr_id: str, body: dict[str, Any], timeout: int = 12) -> dict:
        raise RuntimeError(f"KIS broker POST is blocked in this paper-only project: {path}")


def first_output(payload: dict[str, Any]) -> dict[str, Any]:
    for key in ("output", "output1", "output2"):
        value = payload.get(key)
        if isinstance(value, dict):
            return value
        if isinstance(value, list) and value and isinstance(value[0], dict):
            return value[0]
    return {}


def output_rows(payload: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for key in ("output", "output1", "output2"):
        value = payload.get(key)
        if isinstance(value, list):
            rows.extend([x for x in value if isinstance(x, dict)])
        elif isinstance(value, dict):
            rows.append(value)
    return rows


def num(value: Any) -> float | None:
    if value in (None, "", "-"):
        return None
    try:
        return float(str(value).replace(",", ""))
    except Exception:
        return None


def pick(row: dict[str, Any], *names: str) -> Any:
    for name in names:
        if name in row and row.get(name) not in (None, ""):
            return row.get(name)
    return None


def kis_code(symbol: str) -> str:
    return symbol.upper().replace(".KS", "").replace(".KQ", "")


def kr_symbol(code: str, fallback_suffix: str = ".KS") -> str:
    clean = str(code or "").zfill(6)
    return clean + fallback_suffix
