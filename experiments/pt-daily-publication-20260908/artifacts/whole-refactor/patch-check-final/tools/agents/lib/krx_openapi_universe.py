from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import os
import re
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any


KOSPI_DAILY_URL = "https://data-dbg.krx.co.kr/svc/apis/sto/stk_bydd_trd"
KOSDAQ_DAILY_URL = "https://data-dbg.krx.co.kr/svc/apis/sto/ksq_bydd_trd"
ALLOWED_API_HOSTS = {"data-dbg.krx.co.kr", "data.krx.co.kr", "openapi.krx.co.kr"}
MAX_RESPONSE_BYTES = 20 * 1024 * 1024
CODE_FIELDS = ("ISU_SRT_CD", "ISU_CD", "종목코드", "단축코드", "symbol", "code")
DATE_FIELDS = ("BAS_DD", "기준일", "일자", "date")
MARKET_FIELDS = ("MKT_NM", "시장구분", "시장", "market")


class KrxUniverseError(ValueError):
    pass


class KrxProviderError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


def _official_url(url: str) -> bool:
    parsed = urllib.parse.urlparse(str(url or ""))
    return parsed.scheme == "https" and (parsed.hostname or "").lower() in ALLOWED_API_HOSTS


def _rows_from_json(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict):
        rows = next((payload.get(key) for key in ("OutBlock_1", "output", "data", "items") if isinstance(payload.get(key), list)), None)
    else:
        rows = None
    if not isinstance(rows, list):
        raise KrxUniverseError("response_rows_missing")
    return [row for row in rows if isinstance(row, dict)]


def _code(row: dict[str, Any]) -> str:
    value = next((row.get(key) for key in CODE_FIELDS if row.get(key) not in (None, "")), "")
    code = str(value).strip().upper()
    if not re.fullmatch(r"[0-9A-Z]{6}", code):
        raise KrxUniverseError(f"invalid_krx_symbol_code:{str(value)[:24]}")
    return code


def _row_date(row: dict[str, Any]) -> str | None:
    value = next((row.get(key) for key in DATE_FIELDS if row.get(key) not in (None, "")), None)
    if value is None:
        return None
    text = "".join(ch for ch in str(value) if ch.isdigit())
    if len(text) != 8:
        raise KrxUniverseError(f"invalid_row_date:{str(value)[:24]}")
    return f"{text[:4]}-{text[4:6]}-{text[6:]}"


def parse_api_payload(raw: bytes, *, market: str, expected_date: str, min_members: int = 100) -> list[str]:
    try:
        payload = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise KrxUniverseError("response_is_not_valid_utf8_json") from exc
    if isinstance(payload, dict) and str(payload.get("respCode") or "") not in ("", "200", "0"):
        raise KrxUniverseError(f"provider_response_error:{payload.get('respCode')}")
    rows = _rows_from_json(payload)
    suffix = ".KS" if market == "KOSPI" else ".KQ"
    members: set[str] = set()
    for row in rows:
        row_day = _row_date(row)
        if not row_day:
            raise KrxUniverseError("response_row_date_missing")
        if row_day != expected_date:
            raise KrxUniverseError(f"response_date_mismatch:{row_day}:{expected_date}")
        symbol = f"{_code(row)}{suffix}"
        if symbol in members:
            raise KrxUniverseError(f"duplicate_symbol_in_response:{symbol}")
        members.add(symbol)
    if len(members) < min_members:
        raise KrxUniverseError(f"member_count_below_floor:{market}:{len(members)}:{min_members}")
    return sorted(members)


def parse_manual_export(raw: bytes, *, expected_date: str, min_members: int = 100) -> list[str]:
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = raw.decode("cp949")
        except UnicodeDecodeError as exc:
            raise KrxUniverseError("manual_export_encoding_unsupported") from exc
    stripped = text.lstrip()
    if stripped.startswith(("{", "[")):
        rows = _rows_from_json(json.loads(text))
    else:
        rows = list(csv.DictReader(io.StringIO(text)))
    members: set[str] = set()
    for row in rows:
        row_day = _row_date(row)
        if row_day and row_day != expected_date:
            raise KrxUniverseError(f"manual_export_date_mismatch:{row_day}:{expected_date}")
        market_value = str(next((row.get(key) for key in MARKET_FIELDS if row.get(key)), "")).upper()
        if "KOSDAQ" in market_value or "코스닥" in market_value:
            suffix = ".KQ"
        elif "KOSPI" in market_value or "유가" in market_value:
            suffix = ".KS"
        else:
            raise KrxUniverseError("manual_export_market_missing_or_unsupported")
        symbol = f"{_code(row)}{suffix}"
        if symbol in members:
            raise KrxUniverseError(f"duplicate_symbol_in_manual_export:{symbol}")
        members.add(symbol)
    if len(members) < min_members:
        raise KrxUniverseError(f"manual_member_count_below_floor:{len(members)}:{min_members}")
    return sorted(members)


def fetch_market_day(url: str, *, auth_key: str, day: str, timeout: float = 15.0) -> tuple[bytes, dict[str, str]]:
    if urllib.parse.urlparse(url).hostname != "data-dbg.krx.co.kr" or not _official_url(url):
        raise KrxUniverseError("api_url_not_allowlisted")
    if not auth_key:
        raise KrxUniverseError("auth_key_missing")
    query = urllib.parse.urlencode({"basDd": day.replace("-", "")})
    request = urllib.request.Request(f"{url}?{query}", headers={"AUTH_KEY": auth_key, "Accept": "application/json"})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=timeout) as response:
            if urllib.parse.urlparse(response.geturl()).hostname != "data-dbg.krx.co.kr":
                raise KrxProviderError("krx_response_host_mismatch")
            content_type = str(response.headers.get("Content-Type") or "").lower()
            if "json" not in content_type:
                raise KrxProviderError("krx_response_content_type_not_json")
            body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise KrxProviderError("krx_response_too_large")
            headers = {key.lower(): value for key, value in response.headers.items() if key.lower() in {"content-type", "date", "etag", "last-modified"}}
            return body, headers
    except urllib.error.HTTPError as exc:
        raise KrxProviderError(f"krx_http_{exc.code}", status_code=exc.code) from exc
    except urllib.error.URLError as exc:
        raise KrxProviderError(f"krx_network_error:{type(exc.reason).__name__}") from exc


def _write_exclusive(path: Path, data: bytes, mode: int = 0o440) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise KrxUniverseError(f"immutable_evidence_conflict:{path.name}")
        return
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(tmp_name, path)
        except FileExistsError:
            if path.read_bytes() != data:
                raise KrxUniverseError(f"immutable_evidence_conflict:{path.name}")
        os.unlink(tmp_name)
        os.chmod(path, mode)
    finally:
        try:
            os.unlink(tmp_name)
        except FileNotFoundError:
            pass


def store_raw(root: Path, *, day: str, label: str, raw: bytes, source_url: str, headers: dict[str, str] | None = None, parser: str, validation_floor: int = 100) -> dict[str, Any]:
    digest = hashlib.sha256(raw).hexdigest()
    rel = Path(day[:4]) / day / f"{label}-{digest[:16]}.json.gz"
    path = root / rel
    _write_exclusive(path, gzip.compress(raw, compresslevel=9, mtime=0))
    return {
        "label": label,
        "parser": parser,
        "source_url": source_url,
        "raw_path": str(path.resolve()),
        "raw_sha256": digest,
        "response_headers": headers or {},
        "validation_floor": max(1, int(validation_floor)),
    }


def store_manifest(root: Path, *, day: str, members: list[str], sources: list[dict[str, Any]], attestation: dict[str, Any] | None = None) -> Path:
    canonical = json.dumps({"effective_date": day, "market": "KR", "members": sorted(set(members))}, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    packet = {
        "schema": "paper_trader.krx_official_universe_evidence.v1",
        "effective_date": day,
        "market": "KR",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "canonical_members_sha256": hashlib.sha256(canonical).hexdigest(),
        "member_count": len(set(members)),
        "sources": sources,
        "attestation": attestation or {"mode": "krx_openapi_auth_key"},
    }
    encoded = json.dumps(packet, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8")
    digest = hashlib.sha256(encoded).hexdigest()
    path = root / day[:4] / day / f"manifest-{digest[:16]}.json"
    _write_exclusive(path, encoded)
    return path


def read_raw_source(source: dict[str, Any]) -> bytes:
    path = Path(str(source.get("raw_path") or ""))
    if not path.is_file():
        raise KrxUniverseError("raw_evidence_missing")
    try:
        raw = gzip.decompress(path.read_bytes())
    except Exception as exc:
        raise KrxUniverseError("raw_evidence_gzip_invalid") from exc
    if hashlib.sha256(raw).hexdigest() != source.get("raw_sha256"):
        raise KrxUniverseError("raw_evidence_sha256_mismatch")
    return raw


def verify_manifest(path: str | Path, *, effective_date: str, market: str, members: list[str], source_type: str | None = None) -> dict[str, Any]:
    manifest_path = Path(path)
    if not manifest_path.is_file():
        raise KrxUniverseError("evidence_manifest_missing")
    packet = json.loads(manifest_path.read_text(encoding="utf-8"))
    if packet.get("schema") != "paper_trader.krx_official_universe_evidence.v1":
        raise KrxUniverseError("evidence_manifest_schema_invalid")
    if packet.get("effective_date") != effective_date or packet.get("market") != market:
        raise KrxUniverseError("evidence_manifest_scope_mismatch")
    derived: set[str] = set()
    sources = packet.get("sources") if isinstance(packet.get("sources"), list) else []
    if not sources:
        raise KrxUniverseError("evidence_manifest_sources_missing")
    parsers = [str(source.get("parser") or "") for source in sources if isinstance(source, dict)]
    if source_type == "krx_openapi_daily_trade":
        required = {"krx_openapi_kospi_daily_json", "krx_openapi_kosdaq_daily_json"}
        if set(parsers) != required or len(parsers) != 2:
            raise KrxUniverseError("openapi_evidence_requires_both_markets")
        if any(int(source.get("validation_floor") or 0) < 100 for source in sources):
            raise KrxUniverseError("openapi_evidence_validation_floor_too_low")
        if (packet.get("attestation") or {}).get("mode") != "krx_openapi_auth_key":
            raise KrxUniverseError("openapi_evidence_attestation_invalid")
    if source_type == "krx_official_listing_history_export":
        attestation = packet.get("attestation") if isinstance(packet.get("attestation"), dict) else {}
        if parsers != ["krx_official_export"] or attestation.get("mode") != "user_supplied_official_export" or not str(attestation.get("attested_by") or "").strip():
            raise KrxUniverseError("manual_evidence_attestation_invalid")
    for source in sources:
        if not isinstance(source, dict) or not _official_url(source.get("source_url")):
            raise KrxUniverseError("evidence_source_not_allowlisted")
        raw = read_raw_source(source)
        parser = source.get("parser")
        floor = max(1, int(source.get("validation_floor") or 100))
        if parser == "krx_openapi_kospi_daily_json":
            derived.update(parse_api_payload(raw, market="KOSPI", expected_date=effective_date, min_members=floor))
        elif parser == "krx_openapi_kosdaq_daily_json":
            derived.update(parse_api_payload(raw, market="KOSDAQ", expected_date=effective_date, min_members=floor))
        elif parser == "krx_official_export":
            derived.update(parse_manual_export(raw, expected_date=effective_date, min_members=floor))
        else:
            raise KrxUniverseError("evidence_parser_unsupported")
    if sorted(derived) != sorted(set(members)):
        raise KrxUniverseError("evidence_membership_mismatch")
    canonical = json.dumps({"effective_date": effective_date, "market": market, "members": sorted(set(members))}, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    if packet.get("canonical_members_sha256") != hashlib.sha256(canonical).hexdigest():
        raise KrxUniverseError("evidence_canonical_sha256_mismatch")
    if int(packet.get("member_count") or 0) != len(set(members)):
        raise KrxUniverseError("evidence_member_count_mismatch")
    return packet
