from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import os
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar
from datetime import datetime, timezone
from urllib.parse import quote
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from tools.agents.lib.stage_manifest import load_pipeline_config, declared_stage_metadata
from tools.agents.lib.feature_state import feature_view, read_feature_artifact, historical_summary
from tools.agents.lib.pipeline_state import build_pipeline_state, apply_pipeline_state, queue_state, recommendation_aggregation, approval_counts
from app.config import get_settings
from app.database import (
    calculate_cash,
    calculate_realized_pnl,
    create_portfolio_snapshot,
    generate_sample_csv,
    get_connection,
    get_latest_price,
    get_latest_price_krw,
    import_price_csv,
    import_upbit_candles,
    init_db,
    list_backtest_runs,
    list_external_context_snapshots,
    list_forward_signals,
    list_universe_members,
    upsert_universe_members,
    list_validation_results,
    validation_summary,
    list_strategy_registry,
    validation_coverage,
    latest_research_org_report,
    latest_artifact,
    latest_financial_quality,
    list_recommendation_outcomes,
    list_recommendation_daily_outcomes,
    recommendation_daily_outcome_summary,
    list_recommendation_evaluation_outcomes,
    recommendation_evaluation_outcome_summary,
    latest_recommendation_run,
    list_disclosure_events,
    disclosure_feature_summary,
    recommendation_outcome_summary,
    save_external_context_snapshot,
    save_forward_signal,
    utc_now,
)
from app.symbols import SYMBOL_NAMES, display_name, resolve_symbol
from app.schemas import BacktestRequest, BacktestSweepRequest, ExternalContextSnapshotRequest, ForwardSignalRequest, PriceImportRequest, TradeRequest, UpbitImportRequest, UniverseMemberUpsertRequest, WatchlistCreate
from tools.agents.lib.fx import fx_rate_for_symbol, latest_usdkrw, normalize_trade_price, price_to_krw
from tools.agents.lib.recommendation_history_payload import decode_recommendation_payload
from tools.agents.lib.pipeline_context_contracts import compact_recommendation_item
from tools.agents.lib.portfolio_decision import build_portfolio_decision, capacity_from_morning_report
from tools.agents.lib.supervisor_freshness import prefer_newer_supervisor


settings = get_settings()
BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
SAMPLE_CSV = BASE_DIR / "sample_data" / "prices_sample.csv"


def valuation_snapshot(symbol: str, financial: dict | None = None) -> dict:
    out = {"per": None, "pbr": None, "roe_pct": None, "market_cap": None, "dividend_yield_pct": None, "beta": None, "source": "financial_snapshots"}
    if financial and financial.get("net_income") not in (None, 0) and financial.get("equity") not in (None, 0):
        try:
            out["roe_pct"] = round(float(financial["net_income"]) / float(financial["equity"]) * 100, 2)
        except Exception:
            pass
    try:
        import yfinance as yf
        ticker = yf.Ticker(symbol)
        info = {}
        try:
            info = ticker.get_info() or {}
        except Exception:
            info = getattr(ticker, "info", {}) or {}
        per = info.get("trailingPE") or info.get("forwardPE")
        pbr = info.get("priceToBook")
        roe = info.get("returnOnEquity")
        market_cap = info.get("marketCap")
        dividend_yield = info.get("dividendYield")
        beta = info.get("beta")
        if per is not None:
            out["per"] = round(float(per), 2)
        if pbr is not None:
            out["pbr"] = round(float(pbr), 2)
        if roe is not None:
            out["roe_pct"] = round(float(roe) * 100, 2)
        if market_cap is not None:
            out["market_cap"] = float(market_cap)
        if dividend_yield is not None:
            dy = float(dividend_yield)
            out["dividend_yield_pct"] = round(dy if dy > 1 else dy * 100, 2)
        if beta is not None:
            out["beta"] = round(float(beta), 2)
        if out["per"] is not None or out["pbr"] is not None:
            out["source"] = "yfinance"
    except Exception as exc:
        out["error"] = str(exc)[:180]
    return out


@asynccontextmanager
async def lifespan(_: FastAPI):
    generate_sample_csv(SAMPLE_CSV)
    init_db()
    yield


app = FastAPI(title=settings.app_name, version=settings.app_version, root_path=settings.app_root_path, lifespan=lifespan)
from app.evidence_routes import router as investment_evidence_router
app.include_router(investment_evidence_router)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def cacheable_file_response(path: Path) -> FileResponse:
    # Static assets: short-lived caching (auth/HTML responses keep no-store).
    response = FileResponse(path)
    response.headers["Cache-Control"] = "public, max-age=300, stale-while-revalidate=60"
    return response


def no_cache_file_response(path: Path) -> FileResponse:
    response = FileResponse(path)
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@app.get("/static/{file_path:path}", include_in_schema=False)
def static_file_fallback(file_path: str) -> FileResponse:
    target = (STATIC_DIR / file_path).resolve()
    static_root = STATIC_DIR.resolve()
    if not str(target).startswith(str(static_root)) or not target.is_file():
        raise HTTPException(status_code=404, detail="Static file not found")
    return cacheable_file_response(target)


AUTH_REALM = "paper-trader"
AUTH_EXEMPT_PATHS = {"/health", "/healthz", "/login", "/api/auth/login"}
AUTH_USERS_PATH = Path(os.getenv("PAPER_TRADER_AUTH_USERS", BASE_DIR / "auth_users.json"))


def auth_challenge() -> Response:
    # Do not send WWW-Authenticate for browser/API auth failures.
    # That header makes browsers show a native Basic Auth popup before
    # the SPA can redirect to /login. Login still accepts Basic headers
    # for backward compatibility, but unauthenticated web/API requests
    # should use the custom login page only.
    return JSONResponse({"detail": "Authentication required"}, status_code=401)


def password_hash(password: str, salt: str | None = None) -> dict:
    salt = salt or secrets.token_urlsafe(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000).hex()
    return {"salt": salt, "hash": digest, "algo": "pbkdf2_sha256", "iterations": 200_000}


def verify_password(password: str, stored: dict) -> bool:
    salt = stored.get("salt") or ""
    expected = stored.get("hash") or ""
    iterations = int(stored.get("iterations") or 200_000)
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations).hex()
    return secrets.compare_digest(actual, expected)


def load_auth_users() -> dict:
    if not AUTH_USERS_PATH.exists():
        return {"users": {}}
    try:
        return json.loads(AUTH_USERS_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"users": {}}


def save_auth_users(data: dict) -> None:
    AUTH_USERS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    try:
        AUTH_USERS_PATH.chmod(0o640)
    except OSError:
        pass


def auth_users_enabled() -> bool:
    return bool(load_auth_users().get("users"))


def parse_basic_auth(header: str | None) -> tuple[str, str] | None:
    if not header or not header.startswith("Basic "):
        return None
    try:
        decoded = base64.b64decode(header.split(" ", 1)[1], validate=True).decode("utf-8")
    except Exception:
        return None
    username, sep, password = decoded.partition(":")
    if not sep:
        return None
    return username, password



def session_secret() -> str:
    return os.getenv("PAPER_TRADER_SESSION_SECRET") or os.getenv("PAPER_TRADER_PASSWORD") or "paper-trader-dev-secret"


def _sign_session_payload(payload: str) -> str:
    return hmac.new(session_secret().encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()


def _b64_json(data: dict) -> str:
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _unb64_json(value: str) -> dict | None:
    try:
        padded = value + ("=" * (-len(value) % 4))
        return json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
    except Exception:
        return None


def make_session_token(user_or_username, max_age_seconds: int = 60 * 60 * 12) -> str:
    exp = int(time.time()) + max_age_seconds
    if isinstance(user_or_username, dict):
        payload_data = {
            "username": str(user_or_username.get("username") or ""),
            "roles": user_or_username.get("roles") or [],
            "source": user_or_username.get("source") or "local",
            "exp": exp,
        }
        payload = _b64_json(payload_data)
        return f"v2:{payload}:{_sign_session_payload(payload)}"
    username = str(user_or_username)
    payload = f"{username}:{exp}"
    return f"{payload}:{_sign_session_payload(payload)}"


def verify_session_token(token: str | None) -> dict | None:
    if not token:
        return None
    if token.startswith("v2:"):
        try:
            _version, payload, sig = token.split(":", 2)
        except Exception:
            return None
        if not secrets.compare_digest(sig, _sign_session_payload(payload)):
            return None
        data = _unb64_json(payload) or {}
        try:
            if int(data.get("exp") or 0) < int(time.time()):
                return None
        except Exception:
            return None
        username = str(data.get("username") or "")
        if not username:
            return None
        if data.get("source") == "local":
            user = (load_auth_users().get("users") or {}).get(username)
            if not user or not user.get("active", True):
                return None
        return {"username": username, "roles": data.get("roles") or [], "source": data.get("source") or "local"}
    try:
        username, exp, sig = token.split(":", 2)
        if int(exp) < int(time.time()):
            return None
    except Exception:
        return None
    payload = f"{username}:{exp}"
    if not secrets.compare_digest(sig, _sign_session_payload(payload)):
        return None
    user = (load_auth_users().get("users") or {}).get(username)
    if not user or not user.get("active", True):
        return None
    return {"username": username, "roles": user.get("roles") or [], "source": "local"}


def pjtmgr_auth_enabled() -> bool:
    return (os.getenv("PAPER_TRADER_AUTH_PROVIDER") or "").strip().lower() == "pjtmgr"


def pjtmgr_auth_base_url() -> str:
    return (os.getenv("PJTMGR_AUTH_BASE_URL") or "http://127.0.0.1:9000/pjtmgr").rstrip("/")


def authenticate_pjtmgr_user(username: str, password: str) -> dict | None:
    if not pjtmgr_auth_enabled():
        return None
    jar = CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    body = json.dumps({"login_id": username, "password": password}).encode("utf-8")
    login_req = urllib.request.Request(
        f"{pjtmgr_auth_base_url()}/api/v1/auth/login",
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with opener.open(login_req, timeout=5) as resp:
            if resp.status >= 400:
                return None
        me_req = urllib.request.Request(
            f"{pjtmgr_auth_base_url()}/api/v1/auth/me",
            headers={"Accept": "application/json"},
            method="GET",
        )
        with opener.open(me_req, timeout=5) as resp:
            me = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError:
        return None
    except Exception:
        return None
    permissions = me.get("permissions") or {}
    roles = ["admin"] if permissions.get("admin") or str(me.get("role") or "").lower() == "admin" else ["viewer"]
    return {
        "username": username,
        "display_name": me.get("name") or username,
        "roles": roles,
        "source": "pjtmgr",
        "pjtmgr_user_id": me.get("id"),
        "must_change_password": bool(me.get("must_change_password")),
    }


def authenticate_basic(header: str | None) -> dict | None:
    parsed = parse_basic_auth(header)
    if not parsed:
        return None
    username, password = parsed
    users = load_auth_users().get("users") or {}
    user = users.get(username)
    # Local paper-trader users win for duplicate login IDs.
    if user and user.get("active", True):
        if verify_password(password, user.get("password") or {}):
            return {"username": username, "roles": user.get("roles") or [], "source": "local"}
        return None
    # Backward-compatible env fallback only if no user file exists.
    if not users:
        expected_user = os.getenv("PAPER_TRADER_USERNAME") or ""
        expected_pass = os.getenv("PAPER_TRADER_PASSWORD") or ""
        if expected_user and expected_pass and secrets.compare_digest(username, expected_user) and secrets.compare_digest(password, expected_pass):
            return {"username": username, "roles": ["admin"], "source": "env"}
    return authenticate_pjtmgr_user(username, password)


def current_auth_user(request: Request) -> dict | None:
    return verify_session_token(request.cookies.get("pt_session")) or authenticate_basic(request.headers.get("authorization"))


def require_admin(request: Request) -> dict:
    user = current_auth_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    if "admin" not in (user.get("roles") or []):
        raise HTTPException(status_code=403, detail="Admin role required")
    return user


@app.middleware("http")
async def require_basic_auth(request: Request, call_next):
    root = settings.app_root_path.rstrip("/")
    path = request.url.path
    root_relative = path[len(root):] if root and path.startswith(root + "/") else path
    if root_relative.startswith("/static/"):
        file_path = root_relative.removeprefix("/static/")
        target = (STATIC_DIR / file_path).resolve()
        static_root = STATIC_DIR.resolve()
        if str(target).startswith(str(static_root)) and target.is_file():
            return cacheable_file_response(target)
        return Response("Static file not found", status_code=404)
    if root_relative in AUTH_EXEMPT_PATHS:
        return await call_next(request)
    if not auth_users_enabled() and not (os.getenv("PAPER_TRADER_USERNAME") and os.getenv("PAPER_TRADER_PASSWORD")) and not pjtmgr_auth_enabled():
        return await call_next(request)
    if current_auth_user(request):
        return await call_next(request)
    if root_relative.startswith("/api/"):
        return auth_challenge()
    login_url = f"{root}/login" if root else "/login"
    next_path = root_relative or "/dashboard"
    if request.url.query:
        next_path = f"{next_path}?{request.url.query}"
    if next_path != "/login":
        login_url = f"{login_url}?next={quote(next_path, safe='')}"
    return RedirectResponse(url=login_url, status_code=303)


@app.post("/api/auth/login")
async def login_auth_user(request: Request) -> dict:
    body = await request.json()
    username = str(body.get("username") or body.get("login_id") or "").strip()
    password = str(body.get("password") or "")
    header = "Basic " + base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
    user = authenticate_basic(header)
    if not user:
        raise HTTPException(status_code=401, detail="아이디 또는 비밀번호가 올바르지 않습니다.")
    resp = Response(json.dumps({"ok": True, "user": user}), media_type="application/json")
    cookie_path = settings.app_root_path.rstrip("/") or "/"
    resp.set_cookie("pt_session", make_session_token(user), httponly=True, samesite="lax", secure=False, max_age=60 * 60 * 12, path=cookie_path)
    return resp


@app.post("/api/auth/logout")
def logout_auth_user() -> Response:
    resp = Response(json.dumps({"ok": True}), media_type="application/json")
    cookie_path = settings.app_root_path.rstrip("/") or "/"
    resp.delete_cookie("pt_session", path=cookie_path)
    resp.delete_cookie("pt_session")
    return resp


@app.get("/api/auth/me")
def me_auth_user(request: Request) -> dict:
    user = current_auth_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    return {"user": user}


@app.get("/api/admin/users")
def list_auth_users(request: Request) -> dict:
    require_admin(request)
    users = load_auth_users().get("users") or {}
    return {"items": [{"username": name, "roles": user.get("roles") or [], "active": user.get("active", True), "created_at": user.get("created_at"), "updated_at": user.get("updated_at")} for name, user in sorted(users.items())]}


@app.post("/api/admin/users")
async def create_auth_user(request: Request) -> dict:
    require_admin(request)
    body = await request.json()
    username = str(body.get("username") or "").strip()
    password = str(body.get("password") or "")
    roles = body.get("roles") or []
    if not username or not password:
        raise HTTPException(status_code=400, detail="username and password are required")
    data = load_auth_users(); users = data.setdefault("users", {})
    if username in users:
        raise HTTPException(status_code=409, detail="user already exists")
    users[username] = {"password": password_hash(password), "roles": roles, "active": True, "created_at": utc_now(), "updated_at": utc_now()}
    save_auth_users(data)
    return {"ok": True, "username": username}


@app.delete("/api/admin/users/{username}")
def delete_auth_user(username: str, request: Request) -> dict:
    admin = require_admin(request)
    if username == admin.get("username"):
        raise HTTPException(status_code=400, detail="cannot delete current admin user")
    data = load_auth_users(); users = data.setdefault("users", {})
    if username not in users:
        raise HTTPException(status_code=404, detail="user not found")
    del users[username]
    save_auth_users(data)
    return {"ok": True, "username": username}


@app.post("/api/admin/users/{username}/reset-password")
async def reset_auth_user_password(username: str, request: Request) -> dict:
    require_admin(request)
    body = await request.json()
    password = str(body.get("password") or "")
    if not password:
        raise HTTPException(status_code=400, detail="password is required")
    data = load_auth_users(); users = data.setdefault("users", {})
    if username not in users:
        raise HTTPException(status_code=404, detail="user not found")
    users[username]["password"] = password_hash(password)
    users[username]["updated_at"] = utc_now()
    save_auth_users(data)
    return {"ok": True, "username": username}




def moving_average(values: list[float], window: int) -> float | None:
    if len(values) < window:
        return None
    return sum(values[-window:]) / window


def relative_strength_index(values: list[float], window: int = 14) -> float | None:
    if len(values) <= window:
        return None
    gains = []
    losses = []
    for idx in range(1, len(values)):
        delta = values[idx] - values[idx - 1]
        gains.append(max(delta, 0))
        losses.append(abs(min(delta, 0)))
    avg_gain = sum(gains[-window:]) / window
    avg_loss = sum(losses[-window:]) / window
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def annualized_volatility(values: list[float], window: int = 20) -> float | None:
    if len(values) <= window:
        return None
    returns = []
    for idx in range(-window, 0):
        prev_close = values[idx - 1]
        curr_close = values[idx]
        if prev_close == 0:
            continue
        returns.append((curr_close / prev_close) - 1)
    if len(returns) < 2:
        return None
    mean_return = sum(returns) / len(returns)
    variance = sum((r - mean_return) ** 2 for r in returns) / (len(returns) - 1)
    return (variance ** 0.5) * (252 ** 0.5) * 100


def distance_from_high(values: list[float], window: int = 252) -> float | None:
    if not values:
        return None
    sample = values[-window:] if len(values) >= window else values
    high = max(sample)
    if high == 0:
        return None
    return ((values[-1] / high) - 1) * 100


def get_price_series(symbol: str, conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT symbol, date, open, high, low, close, volume, market, exchange, timeframe,
               close AS regular_close, after_hours_close,
               COALESCE(reference_close, after_hours_close, close) AS reference_close,
               COALESCE(reference_session, CASE WHEN after_hours_close IS NOT NULL THEN 'post_market' ELSE 'regular' END) AS reference_session,
               reference_updated_at
        FROM price_bars
        WHERE symbol = ?
        ORDER BY date ASC
        """,
        (symbol.upper(),),
    ).fetchall()


def get_signal_payload(symbol: str, conn: sqlite3.Connection, short_window: int = 5, long_window: int = 20) -> dict:
    rows = get_price_series(symbol, conn)
    if not rows:
        raise HTTPException(status_code=404, detail=f"No price data for {symbol.upper()}")
    closes = [float(row["close"]) for row in rows]
    latest = rows[-1]
    latest_reference_close = latest["reference_close"] if "reference_close" in latest.keys() else None
    if latest_reference_close is not None:
        closes[-1] = float(latest_reference_close)
    latest_close = closes[-1]
    ma_short = moving_average(closes, short_window)
    ma_long = moving_average(closes, long_window)
    prev_short = moving_average(closes[:-1], short_window) if len(closes) > short_window else None
    prev_long = moving_average(closes[:-1], long_window) if len(closes) > long_window else None
    crossover = "neutral"
    if ma_short is not None and ma_long is not None and prev_short is not None and prev_long is not None:
        if prev_short <= prev_long and ma_short > ma_long:
            crossover = "bullish_cross"
        elif prev_short >= prev_long and ma_short < ma_long:
            crossover = "bearish_cross"
        elif ma_short > ma_long:
            crossover = "bullish"
        elif ma_short < ma_long:
            crossover = "bearish"

    momentum_5d = None
    if len(closes) >= 6:
        momentum_5d = ((latest_close / closes[-6]) - 1) * 100
    rsi_14 = relative_strength_index(closes, 14)
    volatility_20d = annualized_volatility(closes, 20)
    distance_52w_high = distance_from_high(closes, 252)

    return {
        "symbol": symbol.upper(),
        "market": rows[-1]["market"] if "market" in rows[-1].keys() else "stock",
        "exchange": rows[-1]["exchange"] if "exchange" in rows[-1].keys() else None,
        "timeframe": rows[-1]["timeframe"] if "timeframe" in rows[-1].keys() else "1d",
        "latest_close": round(latest_close, 2),
        "latest_date": rows[-1]["date"],
        "regular_close": round(float(rows[-1]["regular_close"]), 2) if "regular_close" in rows[-1].keys() and rows[-1]["regular_close"] is not None else round(float(rows[-1]["close"]), 2),
        "after_hours_close": round(float(rows[-1]["after_hours_close"]), 2) if "after_hours_close" in rows[-1].keys() and rows[-1]["after_hours_close"] is not None else None,
        "reference_session": rows[-1]["reference_session"] if "reference_session" in rows[-1].keys() else "regular",
        "reference_updated_at": rows[-1]["reference_updated_at"] if "reference_updated_at" in rows[-1].keys() else None,
        "ma_short": round(ma_short, 2) if ma_short is not None else None,
        "ma_long": round(ma_long, 2) if ma_long is not None else None,
        "short_window": short_window,
        "long_window": long_window,
        "crossover_signal": crossover,
        "momentum_5d_pct": round(momentum_5d, 2) if momentum_5d is not None else None,
        "rsi_14": round(rsi_14, 2) if rsi_14 is not None else None,
        "volatility_20d_pct": round(volatility_20d, 2) if volatility_20d is not None else None,
        "distance_52w_high_pct": round(distance_52w_high, 2) if distance_52w_high is not None else None,
    }


def compute_portfolio(conn: sqlite3.Connection) -> dict:
    positions_rows = conn.execute(
        "SELECT symbol, quantity, average_cost, updated_at FROM positions WHERE quantity > 0 ORDER BY symbol"
    ).fetchall()
    cash = calculate_cash(conn)
    realized_pnl = calculate_realized_pnl(conn)
    fx = latest_usdkrw(conn)
    positions = []
    positions_value = 0.0
    unrealized_pnl = 0.0
    for row in positions_rows:
        latest_price = get_latest_price(row["symbol"], conn)
        if latest_price is None:
            latest_price = row["average_cost"]
        latest_price_krw = price_to_krw(row["symbol"], latest_price, fx)
        market_value = latest_price_krw * row["quantity"]
        position_unrealized = (latest_price_krw - row["average_cost"]) * row["quantity"]
        positions_value += market_value
        unrealized_pnl += position_unrealized
        positions.append(
            {
                "symbol": row["symbol"],
                "quantity": round(float(row["quantity"]), 4),
                "average_cost": round(float(row["average_cost"]), 2),
                "average_cost_currency": "KRW",
                "last_price": round(float(latest_price), 2),
                "last_price_krw": round(float(latest_price_krw), 2),
                "fx_rate": round(fx_rate_for_symbol(row["symbol"], fx), 4),
                "fx_date": fx.get("date"),
                "fx_source": fx.get("source"),
                "market_value": round(market_value, 2),
                "unrealized_pnl": round(position_unrealized, 2),
                "updated_at": row["updated_at"],
            }
        )

    total_value = cash + positions_value
    return {
        "initial_cash": settings.initial_cash,
        "base_currency": "KRW",
        "fx": fx,
        "cash": round(cash, 2),
        "positions_value": round(positions_value, 2),
        "total_value": round(total_value, 2),
        "unrealized_pnl": round(unrealized_pnl, 2),
        "realized_pnl": round(realized_pnl, 2),
        "positions": positions,
    }


def max_drawdown_pct(equity_curve: list[dict]) -> float:
    peak = None
    worst = 0.0
    for point in equity_curve:
        value = float(point["equity"])
        peak = value if peak is None else max(peak, value)
        if peak and peak > 0:
            worst = min(worst, (value / peak - 1) * 100)
    return round(worst, 2)


def persist_backtest_result(conn: sqlite3.Connection, result: dict, params: dict) -> None:
    import json
    conn.execute(
        """
        INSERT INTO backtest_runs (
            run_at, symbol, strategy, params_json, bars, total_return_pct, buy_hold_return_pct,
            max_drawdown_pct, trade_count, win_rate_pct, profit_factor, final_equity
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            utc_now(), result["symbol"], result["strategy"], json.dumps(params, sort_keys=True),
            result["bars"], result["total_return_pct"], result["buy_hold_return_pct"],
            result["max_drawdown_pct"], result["trade_count"], result["win_rate_pct"],
            result["profit_factor"], result["final_equity"],
        ),
    )


def run_backtest(payload: BacktestRequest, conn: sqlite3.Connection) -> dict:
    rows = get_price_series(payload.symbol, conn)
    if len(rows) < 3:
        raise HTTPException(status_code=400, detail="Not enough price data for backtest")
    if payload.strategy == "ma_cross" and payload.short_window >= payload.long_window:
        raise HTTPException(status_code=400, detail="short_window must be less than long_window")
    if payload.strategy == "rsi_reversion" and payload.rsi_buy >= payload.rsi_sell:
        raise HTTPException(status_code=400, detail="rsi_buy must be lower than rsi_sell")

    cash = float(payload.initial_cash)
    quantity = 0.0
    entry_price = 0.0
    trades = []
    equity_curve = []
    closes: list[float] = []
    fee_rate = payload.fee_bps / 10000
    slip_rate = payload.slippage_bps / 10000

    def buy(row, reason: str):
        nonlocal cash, quantity, entry_price
        if quantity > 0 or cash <= 0:
            return
        fill = float(row["close"]) * (1 + slip_rate)
        spendable = cash / (1 + fee_rate)
        qty = spendable / fill
        fee = spendable * fee_rate
        notional = qty * fill
        cash -= notional + fee
        quantity = qty
        entry_price = fill
        trades.append({"date": row["date"], "side": "BUY", "price": round(fill, 6), "quantity": qty, "fee": round(fee, 6), "reason": reason})

    def sell(row, reason: str):
        nonlocal cash, quantity, entry_price
        if quantity <= 0:
            return
        fill = float(row["close"]) * (1 - slip_rate)
        notional = quantity * fill
        fee = notional * fee_rate
        pnl = (fill - entry_price) * quantity - fee
        cash += notional - fee
        trades.append({"date": row["date"], "side": "SELL", "price": round(fill, 6), "quantity": quantity, "fee": round(fee, 6), "pnl": round(pnl, 6), "reason": reason})
        quantity = 0.0
        entry_price = 0.0

    prev_short = prev_long = None
    for row in rows:
        close = float(row["close"])
        closes.append(close)
        if payload.strategy == "ma_cross":
            ma_short = moving_average(closes, payload.short_window)
            ma_long = moving_average(closes, payload.long_window)
            if ma_short is not None and ma_long is not None and prev_short is not None and prev_long is not None:
                if prev_short <= prev_long and ma_short > ma_long:
                    buy(row, "ma_bull_cross")
                elif prev_short >= prev_long and ma_short < ma_long:
                    sell(row, "ma_bear_cross")
            if ma_short is not None and ma_long is not None:
                prev_short, prev_long = ma_short, ma_long
        else:
            rsi = relative_strength_index(closes, payload.rsi_window)
            if rsi is not None:
                if rsi <= payload.rsi_buy:
                    buy(row, f"rsi<={payload.rsi_buy}")
                elif rsi >= payload.rsi_sell:
                    sell(row, f"rsi>={payload.rsi_sell}")
        equity_curve.append({"date": row["date"], "equity": round(cash + quantity * close, 2)})

    if quantity > 0:
        sell(rows[-1], "final_close")
        equity_curve[-1] = {"date": rows[-1]["date"], "equity": round(cash, 2)}

    sells = [t for t in trades if t["side"] == "SELL"]
    wins = [t for t in sells if t.get("pnl", 0) > 0]
    gross_profit = sum(t.get("pnl", 0) for t in sells if t.get("pnl", 0) > 0)
    gross_loss = abs(sum(t.get("pnl", 0) for t in sells if t.get("pnl", 0) < 0))
    final_equity = cash
    total_return = ((final_equity / payload.initial_cash) - 1) * 100
    buy_hold_return = ((float(rows[-1]["close"]) / float(rows[0]["close"])) - 1) * 100
    return {
        "symbol": payload.symbol.upper(),
        "strategy": payload.strategy,
        "bars": len(rows),
        "initial_cash": payload.initial_cash,
        "final_equity": round(final_equity, 2),
        "total_return_pct": round(total_return, 2),
        "buy_hold_return_pct": round(buy_hold_return, 2),
        "max_drawdown_pct": max_drawdown_pct(equity_curve),
        "trade_count": len(sells),
        "win_rate_pct": round((len(wins) / len(sells) * 100), 2) if sells else 0,
        "profit_factor": round(gross_profit / gross_loss, 2) if gross_loss else None,
        "trades": trades[-20:],
        "equity_curve": equity_curve[-200:],
    }



def latest_recommendation_payload(conn: sqlite3.Connection, symbol: str) -> dict | None:
    row = conn.execute(
        """
        SELECT id, run_at, target_1, stop_reference, payload_json
        FROM recommendation_history
        WHERE symbol = ?
        ORDER BY run_at DESC, id DESC
        LIMIT 1
        """,
        (symbol,),
    ).fetchone()
    if not row:
        return None
    payload = decode_recommendation_payload(row["payload_json"])
    payload.setdefault("recommendation_history_id", row["id"])
    payload.setdefault("run_at", row["run_at"])
    payload.setdefault("target_1", row["target_1"])
    payload.setdefault("stop_reference", row["stop_reference"])
    return payload


def extended_session_profile(symbol: str) -> dict:
    market = "KR" if symbol.endswith((".KS", ".KQ")) or symbol[:6].isdigit() else "US"
    if market == "US":
        return {
            "market": "US",
            "extended_session_capable": True,
            "sessions": ["daytime", "pre_market", "regular", "after_market"],
            "policy": "use_pre_after_quotes_for_chase_risk_only_until_live_order_support_is_explicitly_enabled",
        }
    return {
        "market": "KR",
        "extended_session_capable": True,
        "sessions": ["krx_pre_close_0830_0840", "regular_0900_1530", "krx_after_close_1540_1600", "after_hours_single_price_1600_1800", "nxt_if_eligible_pre_main_after"],
        "policy": "treat NXT and after-hours availability as symbol/session capability; use current implementation as paper-only risk and exit planning",
    }


def position_response_policy(symbol: str, recommendation: dict | None, entry_price: float, stop_price: float) -> dict:
    rec = recommendation or {}
    vb = rec.get("validation_basis") or {}
    fq = rec.get("financial_quality") or {}
    disclosures = rec.get("disclosure_risk") or {}
    strategy_id = str(rec.get("strategy_id") or rec.get("logic") or rec.get("source_strategy_id") or "").lower()
    fund = rec.get("fund_recommendation_consensus") or rec.get("fund_consensus") or {}
    style_text = " ".join(
        str(x).lower()
        for x in [
            rec.get("strategy_role"),
            rec.get("target_price_source_label"),
            fund.get("support_type"),
            " ".join(str(y.get("style") or "") for y in (fund.get("fund_details") or [])[:6] if isinstance(y, dict)),
        ]
        if x
    )
    financial_adjustment = float(rec.get("financial_score_adjustment") or fq.get("score_adjustment") or 0)
    supports = fq.get("supports") or []
    warnings = fq.get("warnings") or []
    high_disclosure = int(disclosures.get("high") or 0)
    medium_disclosure = int(disclosures.get("medium") or 0)
    buy_fund_count = int(fund.get("buy_fund_count") or rec.get("buy_fund_count") or 0)
    fundamental_tags = {"value", "quality", "garp", "dividend", "financial_safety", "fundamental"}
    speculative_terms = ("event", "issue", "volume", "breakout", "momentum", "theme", "mover", "surge")
    fundamental_score = 0
    if financial_adjustment > 0:
        fundamental_score += 2
    if supports:
        fundamental_score += 2
    if buy_fund_count >= 2:
        fundamental_score += 2
    if any(tag in style_text or tag in strategy_id for tag in fundamental_tags):
        fundamental_score += 2
    if warnings:
        fundamental_score -= 2
    if high_disclosure:
        fundamental_score -= 3
    speculative_score = 0
    if any(term in strategy_id or term in style_text for term in speculative_terms):
        speculative_score += 3
    if high_disclosure or medium_disclosure >= 2:
        speculative_score += 2
    if not supports and financial_adjustment <= 0:
        speculative_score += 1
    if fundamental_score >= 4 and speculative_score < 4:
        category = "fundamental_accumulation_candidate"
        primary = "average_down_on_confirmed_discount"
        average_down_allowed = True
        stop_discipline = "soft_stop_reassess_first"
        trigger_pct = 3.0
        max_adds = 2
        reason = "financial/fund consensus support allows discount accumulation, but only after thesis remains intact"
    elif speculative_score >= 3:
        category = "speculative_alpha_or_event_trade"
        primary = "cut_loss_no_average_down"
        average_down_allowed = False
        stop_discipline = "hard_stop"
        trigger_pct = None
        max_adds = 0
        reason = "event/momentum alpha should not be averaged down when the move fails"
    else:
        category = "mixed_or_unproven_candidate"
        primary = "hold_or_reduce_until_revalidated"
        average_down_allowed = False
        stop_discipline = "hard_stop_or_manual_recheck"
        trigger_pct = None
        max_adds = 0
        reason = "not enough durable thesis evidence to justify adding into weakness"
    return {
        "policy": "paper_only_position_response_v1",
        "category": category,
        "primary_action_on_drawdown": primary,
        "average_down_allowed": average_down_allowed,
        "average_down_trigger_pct": trigger_pct,
        "max_average_down_adds": max_adds,
        "stop_discipline": stop_discipline,
        "hard_stop_price": stop_price,
        "thesis_recheck": {
            "required_before_average_down": average_down_allowed,
            "checks": [
                "financial_quality_not_deteriorated",
                "no_new_high_risk_disclosure",
                "fund_consensus_not_reversed",
                "price_drop_not_market_wide_liquidity_crash",
            ],
        },
        "evidence": {
            "fundamental_score": fundamental_score,
            "speculative_score": speculative_score,
            "financial_adjustment": financial_adjustment,
            "financial_supports": supports[:3],
            "financial_warnings": warnings[:3],
            "buy_fund_count": buy_fund_count,
            "disclosure_high": high_disclosure,
            "disclosure_medium": medium_disclosure,
            "strategy_id": strategy_id,
        },
        "reason": reason,
    }


def build_paper_protective_plan(symbol: str, quantity: float, entry_price: float, recommendation: dict | None) -> dict:
    rec = recommendation or {}
    targets = [rec.get("target_1"), rec.get("target_2"), rec.get("target_3")]
    targets = [normalize_trade_price(symbol, float(x)) for x in targets if x is not None and float(x) > 0]
    if not targets:
        targets = [normalize_trade_price(symbol, entry_price * 1.03), normalize_trade_price(symbol, entry_price * 1.06)]
    stop = rec.get("stop_reference") or rec.get("stop_price")
    if stop is None or float(stop) <= 0:
        stop = entry_price * 0.93
    stop = normalize_trade_price(symbol, float(stop))
    qty = float(quantity)
    first_qty = max(0.0, round(qty * 0.4, 6))
    second_qty = max(0.0, round(qty * 0.3, 6))
    third_qty = max(0.0, round(qty - first_qty - second_qty, 6))
    legs = []
    for idx, (target, leg_qty) in enumerate(zip(targets[:3], [first_qty, second_qty, third_qty]), start=1):
        if leg_qty <= 0:
            continue
        legs.append({
            "type": "take_profit",
            "level": idx,
            "quantity": leg_qty,
            "limit_price": target,
            "status": "paper_pending",
        })
    legs.append({"type": "stop_loss", "quantity": qty, "stop_price": stop, "status": "paper_pending"})
    legs.append({
        "type": "trailing_stop",
        "quantity": qty,
        "trail_pct": 3.0,
        "activation": "after_first_target_or_intraday_gain_5pct",
        "status": "paper_pending",
    })
    response_policy = position_response_policy(symbol, rec, entry_price, stop)
    if response_policy.get("average_down_allowed"):
        legs.append({
            "type": "average_down_candidate",
            "quantity_hint": "risk_budget_limited",
            "trigger_pct": response_policy.get("average_down_trigger_pct"),
            "max_adds": response_policy.get("max_average_down_adds"),
            "requires_thesis_recheck": True,
            "status": "paper_watch",
        })
    target_1 = targets[0] if targets else None
    chase_above = normalize_trade_price(symbol, min(target_1, entry_price * 1.04)) if target_1 else normalize_trade_price(symbol, entry_price * 1.04)
    return {
        "mode": "paper_only_protective_bracket",
        "real_trading": False,
        "order_calls": "none",
        "symbol": symbol,
        "entry_price": entry_price,
        "quantity": qty,
        "extended_session": extended_session_profile(symbol),
        "entry_guards": {
            "chase_above_price": chase_above,
            "block_if_open_at_or_above_target_1": bool(target_1),
            "gap_up_watch_pct": 4.0,
            "opening_range_minutes": 15,
            "opening_range_rule": "if first 5-15m high fades below VWAP/opening-range support, cancel or reduce paper entry",
        },
        "exit_policy": {
            "attach_on_buy_request": True,
            "take_profit_style": "scale_out_40_30_30",
            "stop_style": "hard_stop_plus_trailing_after_momentum",
            "after_hours_policy": "if target touched but not exited, surface after-hours/NXT exit candidate; prefer limit/partial fills over chasing thin liquidity",
        },
        "position_response_policy": response_policy,
        "legs": legs,
    }


def persist_paper_protective_plan(conn: sqlite3.Connection, trade_id: int, plan: dict) -> None:
    now = utc_now()
    conn.execute(
        """
        INSERT INTO paper_protective_orders (source_trade_id, symbol, status, plan_json, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(source_trade_id) DO UPDATE SET
            symbol = excluded.symbol,
            status = excluded.status,
            plan_json = excluded.plan_json,
            updated_at = excluded.updated_at
        """,
        (trade_id, plan.get("symbol"), "paper_pending", json.dumps(plan, ensure_ascii=False), now, now),
    )

def execute_trade(side: str, payload: TradeRequest) -> dict:
    symbol = payload.symbol.upper().strip()
    with get_connection() as conn:
        latest_price = get_latest_price(symbol, conn)
        trade_price = payload.price or latest_price
        if trade_price is None:
            raise HTTPException(status_code=404, detail=f"No price data for {symbol}")

        trade_price = normalize_trade_price(symbol, trade_price)
        quantity = float(payload.quantity)
        fx = latest_usdkrw(conn)
        trade_price_krw = price_to_krw(symbol, trade_price, fx)
        notional = trade_price_krw * quantity
        cash = calculate_cash(conn)
        current_position = conn.execute(
            "SELECT symbol, quantity, average_cost FROM positions WHERE symbol = ?",
            (symbol,),
        ).fetchone()

        if side == "BUY" and notional > cash:
            raise HTTPException(status_code=400, detail="Insufficient cash for trade")
        if side == "SELL":
            available_qty = float(current_position["quantity"]) if current_position else 0.0
            if quantity > available_qty:
                raise HTTPException(status_code=400, detail="Insufficient position to sell")

        executed_at = utc_now()
        conn.execute(
            """
            INSERT INTO paper_trades (symbol, side, quantity, price, notional, fees, executed_at, created_at)
            VALUES (?, ?, ?, ?, ?, 0, ?, ?)
            """,
            (symbol, side, quantity, trade_price, notional, executed_at, executed_at),
        )

        if side == "BUY":
            old_qty = float(current_position["quantity"]) if current_position else 0.0
            old_avg = float(current_position["average_cost"]) if current_position else 0.0
            new_qty = old_qty + quantity
            # 평균단가 기준으로 포지션을 단순 추적한다.
            new_avg = normalize_trade_price(symbol, ((old_qty * old_avg) + notional) / new_qty)
            conn.execute(
                """
                INSERT INTO positions (symbol, quantity, average_cost, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(symbol) DO UPDATE SET
                    quantity = excluded.quantity,
                    average_cost = excluded.average_cost,
                    updated_at = excluded.updated_at
                """,
                (symbol, new_qty, new_avg, executed_at),
            )
        else:
            remaining_qty = float(current_position["quantity"]) - quantity
            if remaining_qty <= 0:
                conn.execute("DELETE FROM positions WHERE symbol = ?", (symbol,))
            else:
                conn.execute(
                    "UPDATE positions SET quantity = ?, updated_at = ? WHERE symbol = ?",
                    (remaining_qty, executed_at, symbol),
                )

        create_portfolio_snapshot(conn)
        trade = dict(conn.execute("SELECT * FROM paper_trades ORDER BY id DESC LIMIT 1").fetchone())
        trade["price_krw"] = round(trade_price_krw, 2)
        trade["fx_rate"] = round(fx_rate_for_symbol(symbol, fx), 4)
        trade["fx_date"] = fx.get("date")
        trade["fx_source"] = fx.get("source")
        trade["notional_currency"] = "KRW"
        if side == "BUY":
            recommendation = latest_recommendation_payload(conn, symbol)
            plan = build_paper_protective_plan(symbol, quantity, trade_price, recommendation)
            persist_paper_protective_plan(conn, int(trade["id"]), plan)
            trade["paper_protective_plan"] = plan
        return trade


@app.get("/healthz")
@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/meta")
def meta() -> dict:
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "root_path": settings.app_root_path,
    }


@app.get("/api/watchlist")
def list_watchlist() -> dict:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM watchlist_items ORDER BY symbol").fetchall()
        return {"items": [dict(row) for row in rows]}


@app.post("/api/watchlist", status_code=201)
def create_watchlist_item(payload: WatchlistCreate) -> dict:
    with get_connection() as conn:
        try:
            cursor = conn.execute(
                "INSERT INTO watchlist_items (symbol, note, created_at) VALUES (?, ?, ?)",
                (payload.symbol.upper().strip(), payload.note, utc_now()),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="Symbol already exists in watchlist") from None
        row = conn.execute("SELECT * FROM watchlist_items WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return dict(row)


@app.delete("/api/watchlist/{item_id}")
def delete_watchlist_item(item_id: int) -> dict:
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM watchlist_items WHERE id = ?", (item_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Watchlist item not found")
        return {"deleted": True}


@app.get("/api/prices/{symbol}")
def get_prices(symbol: str) -> dict:
    with get_connection() as conn:
        rows = get_price_series(symbol, conn)
        if not rows:
            raise HTTPException(status_code=404, detail=f"No price data for {symbol.upper()}")
        return {"symbol": symbol.upper(), "prices": [dict(row) for row in rows]}


@app.post("/api/prices/import")
def import_prices(payload: PriceImportRequest) -> dict:
    try:
        result = import_price_csv(payload.csv_path)
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, **result, "csv_path": payload.csv_path}


@app.post("/api/crypto/upbit/import")
def import_upbit_prices(payload: UpbitImportRequest) -> dict:
    try:
        result = import_upbit_candles(payload.symbol, payload.timeframe, payload.count)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Upbit import failed: {exc}") from exc
    return {"ok": True, **result}


@app.get("/api/signals")
def get_signals() -> dict:
    with get_connection() as conn:
        symbols = [
            row["symbol"]
            for row in conn.execute("SELECT symbol FROM watchlist_items ORDER BY symbol").fetchall()
        ]
        if not symbols:
            symbols = [
                row["symbol"]
                for row in conn.execute("SELECT DISTINCT symbol FROM price_bars ORDER BY symbol").fetchall()
            ]
        return {"items": [get_signal_payload(symbol, conn) for symbol in symbols]}


@app.get("/api/signals/{symbol}")
def get_signal(symbol: str) -> dict:
    with get_connection() as conn:
        return get_signal_payload(symbol, conn)


@app.post("/api/external-context/snapshots", status_code=201)
def create_external_context_snapshot(payload: ExternalContextSnapshotRequest) -> dict:
    context = payload.model_dump()
    context["captured_at"] = context.get("captured_at") or utc_now()
    snapshot_id = save_external_context_snapshot(context)
    return {"ok": True, "id": snapshot_id, "context": context}


@app.get("/api/external-context/snapshots")
def get_external_context_snapshots(limit: int = Query(default=20, ge=1, le=200)) -> dict:
    return {"items": list_external_context_snapshots(limit)}


@app.get("/api/external-context/latest")
def get_latest_external_context() -> dict:
    items = list_external_context_snapshots(1)
    return items[0] if items else {"context": None}


@app.post("/api/forward-signals", status_code=201)
def create_forward_signal(payload: ForwardSignalRequest) -> dict:
    signal = payload.model_dump()
    signal["signal_at"] = signal.get("signal_at") or utc_now()
    signal.update(signal.pop("payload", {}) or {})
    signal_id = save_forward_signal(signal)
    return {"ok": True, "id": signal_id, "signal": signal}


@app.get("/api/forward-signals")
def get_forward_signals(limit: int = Query(default=100, ge=1, le=500)) -> dict:
    return {"items": list_forward_signals(limit)}


def _merge_symbol_name(names: dict, symbol: str | None, name: str | None = None) -> None:
    if not symbol:
        return
    symbol = str(symbol).strip().upper()
    if not symbol:
        return
    clean_name = str(name or "").strip()
    if clean_name and clean_name != symbol:
        names[symbol] = clean_name
    elif symbol not in names:
        resolved = display_name(symbol)
        names[symbol] = resolved if resolved and resolved != symbol else symbol


def _merge_symbol_names_from_rows(names: dict, rows: list) -> None:
    for row in rows:
        if not isinstance(row, dict):
            continue
        row_name = row.get("name") or row.get("company_name") or row.get("symbol_name") or row.get("display_name") or row.get("corp_name")
        _merge_symbol_name(names, row.get("symbol"), row_name)
        for holding in row.get("holdings") or []:
            if not isinstance(holding, dict):
                continue
            holding_name = holding.get("name") or holding.get("company_name") or holding.get("symbol_name") or holding.get("display_name") or holding.get("corp_name")
            _merge_symbol_name(names, holding.get("symbol"), holding_name)


@app.get("/api/symbols/names")
def get_symbol_names() -> dict:
    names = dict(SYMBOL_NAMES)
    artifacts = [
        STATIC_DIR / "common_universe_latest.json",
        STATIC_DIR / "fund_performance_evaluator_latest.json",
        STATIC_DIR / "recommendations_latest.json",
        STATIC_DIR / "recommendation_history.json",
        STATIC_DIR / "recommendation_evaluation_outcomes.json",
    ]
    for artifact in artifacts:
        try:
            payload = json.loads(artifact.read_text(encoding="utf-8"))
        except Exception:
            continue
        rows = payload.get("items") or payload.get("recommendations") or payload.get("evaluations") or []
        _merge_symbol_names_from_rows(names, rows)
    try:
        with get_connection() as conn:
            rows = conn.execute("SELECT symbol, payload_json FROM universe_members").fetchall()
        for row in rows:
            try:
                payload = json.loads(row["payload_json"] or "{}")
            except Exception:
                payload = {}
            _merge_symbol_name(names, row["symbol"], payload.get("name") or payload.get("company_name") or payload.get("symbol_name"))
    except Exception:
        pass
    return {"names": names}


@app.get("/api/strategies")
def get_strategies() -> dict:
    return {"items": list_strategy_registry()}


@app.get("/api/validation/coverage")
def get_validation_coverage() -> dict:
    return validation_coverage()


def _read_json_file(path: str) -> dict:
    p = Path(path)
    if not p.exists():
        return {"status": "missing", "path": path}
    try:
        data = json.loads(p.read_text())
    except Exception as exc:
        return {"status": "error", "path": path, "error": str(exc)}
    try:
        data["mtime"] = p.stat().st_mtime
        data["age_sec"] = round(time.time() - p.stat().st_mtime, 1)
    except Exception:
        pass
    return data if isinstance(data, dict) else {"status": "ok", "items": data}


@app.get("/api/validation/worker-status")
def get_validation_worker_status() -> dict:
    worker = _read_json_file("/tmp/validation_worker_status.json")
    capacity = _read_json_file("/tmp/validation_capacity_worker_cron.out")
    simulation = _read_json_file("/tmp/current_recommendation_simulation_validation_latest.json")
    current = _read_json_file("/tmp/current_recommendation_validation_latest.json")
    cadence = worker.get("cadence_recommendation") or capacity.get("cadence_recommendation")
    next_run_at = None
    if worker.get("mtime") and cadence:
        try:
            mult = 60 if str(cadence).endswith("m") else 1
            amount = int(str(cadence).rstrip("ms"))
            next_run_at = worker["mtime"] + amount * mult
        except Exception:
            next_run_at = None
    return {
        "status": worker.get("status") or "unknown",
        "worker": worker,
        "capacity": capacity,
        "simulation": simulation,
        "current_recommendation": current,
        "next_run_at": next_run_at,
        "next_run_in_sec": round(next_run_at - time.time(), 1) if next_run_at else None,
    }


@app.get("/api/validation/summary")
def get_validation_summary() -> dict:
    return validation_summary()


@app.get("/api/validation/results")
def get_validation_results(limit: int = Query(default=500, ge=1, le=2000), logic: str | None = None) -> dict:
    return {"items": list_validation_results(limit=limit, logic=logic)}


@app.get("/api/recommendations/audit/status")
def get_recommendation_audit_status() -> dict:
    return read_tmp_json("/tmp/audit_status_latest.json", {"status": "not_run"})


@app.get("/api/recommendations/audit/latest")
def get_latest_recommendation_audit(
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    cutoff: str | None = None,
    result: str | None = None,
    action: str | None = Query(default=None),
    dedupe: bool = Query(default=True),
) -> dict:
    path = Path("/tmp/recommendation_audit_latest.json")
    if not path.exists():
        return {"audit": None}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=500, detail=f"Invalid recommendation audit file: {exc}") from exc

    all_items = data.get("items") or []
    full_output = data.get("full_output")
    expected_total = data.get("items_total_filtered") or data.get("items_total_audited") or len(all_items)
    if full_output and Path(str(full_output)).exists() and (not all_items or expected_total > len(all_items)):
        try:
            full_data = json.loads(Path(str(full_output)).read_text(encoding="utf-8"))
            all_items = full_data.get("items") or []
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=500, detail=f"Invalid recommendation audit full file: {exc}") from exc
    items = [x for x in all_items if x.get("status") == "audited"]
    if action:
        items = [x for x in items if x.get("action") == action]
    if cutoff:
        items = [x for x in items if x.get("cutoff") == cutoff]
    if result:
        items = [x for x in items if x.get("result") == result]
    items.sort(
        key=lambda x: (
            str(x.get("cutoff") or ""),
            {"success": 3, "timeout": 2, "fail": 1}.get(x.get("result"), 0),
            float(x.get("excess_return_pct") or 0),
        ),
        reverse=True,
    )
    if dedupe:
        seen = set()
        deduped = []
        for item in items:
            key = (item.get("symbol"), item.get("cutoff"), item.get("result"))
            if key in seen:
                continue
            seen.add(key)
            deduped.append(item)
        items = deduped
    total_filtered = len(items)
    data["items"] = items[offset : offset + limit]
    data["items_total_raw"] = len(all_items)
    data["items_total_filtered"] = total_filtered
    data["items_limit"] = limit
    data["items_offset"] = offset
    data["items_deduped"] = dedupe
    data["latest_cutoff"] = items[0].get("cutoff") if items else None
    return data


@app.get("/api/recommendations/latest")
def get_latest_recommendations(
    detail: str = Query(default="compact", pattern="^(compact|full)$"),
    limit: int = Query(default=20, ge=1, le=100),
) -> dict:
    if not isinstance(detail, str):
        detail = "compact"
    try:
        limit = int(limit)
    except Exception:
        limit = 20
    data = latest_recommendation_run()
    file_data = read_tmp_json("/tmp/recommendations_latest.json", {}, prefer_db=False)
    if file_data:
        data_run_at = str((data or {}).get("run_at") or "")
        file_run_at = str(file_data.get("run_at") or "")
        if not data or (file_run_at and file_run_at >= data_run_at):
            data = file_data
    if not data and detail == "compact":
        compact = Path("/tmp/recommendations_status_latest.json")
        if compact.exists():
            data = read_tmp_json(str(compact), {"recommendations": None})
            if isinstance(data.get("top_items"), list):
                data = dict(data)
                data["items"] = data.get("top_items", [])[:limit]
                data["items_limit"] = limit
            return data
    if not data:
        data = read_tmp_json("/tmp/recommendations_latest.json", {"recommendations": None})
    if detail == "full":
        return {**data, **recommendation_aggregation(data)}
    return compact_recommendation_response(data, limit=limit)


@app.get("/api/recommendations/shadow/latest")
def get_latest_shadow_recommendations() -> dict:
    config = load_pipeline_config()
    root = Path(__file__).resolve().parents[1]
    return feature_view(config, "shadow_recommendations", {
        path: read_feature_artifact(Path(path) if path.startswith("/") else root / path)
        for path in declared_stage_metadata(config, "shadow_recommendations")["produces"]
    })


@app.get("/api/recommendations/extreme-direction/latest")
def get_latest_extreme_direction_score() -> dict:
    return read_tmp_json("/tmp/extreme_direction_score_latest.json", {"status": "not_run", "shadow_only": True, "items": []}, prefer_db=False)


@app.get("/api/recommendations/history")
def get_recommendation_history(
    runs: int = Query(default=20, ge=1, le=200),
    symbol: str | None = None,
    market: str | None = None,
    action: str | None = None,
) -> dict:
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS recommendation_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_at TEXT NOT NULL,
                symbol TEXT NOT NULL,
                market TEXT,
                action TEXT NOT NULL,
                score REAL,
                strategy_id TEXT,
                target_1 REAL,
                stop_reference REAL,
                confidence_grade TEXT,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(run_at, symbol)
            )
        """)
        run_rows = conn.execute("SELECT DISTINCT run_at FROM recommendation_history ORDER BY run_at DESC LIMIT ?", (runs,)).fetchall()
        run_ats = [r["run_at"] for r in run_rows]
        if not run_ats:
            return {"runs": [], "items": [], "summary": {"run_count": 0, "item_count": 0}}
        placeholders = ",".join("?" for _ in run_ats)
        where = [f"run_at IN ({placeholders})"]
        params: list = list(run_ats)
        if symbol:
            where.append("symbol = ?")
            params.append(symbol.strip().upper())
        if market:
            where.append("market = ?")
            params.append(market.strip().upper())
        if action:
            where.append("action = ?")
            params.append(action.strip())
        rows = conn.execute(
            f"""
            SELECT run_at, symbol, market, action, score, strategy_id, target_1, stop_reference, confidence_grade, payload_json
            FROM recommendation_history
            WHERE {' AND '.join(where)}
            ORDER BY run_at DESC, market ASC, score DESC
            """,
            params,
        ).fetchall()
    latest_prices = {}
    symbols = sorted({r["symbol"] for r in rows})
    if symbols:
        placeholders2 = ",".join("?" for _ in symbols)
        with get_connection() as conn:
            price_rows = conn.execute(
                f'''SELECT symbol, date, close AS regular_close, after_hours_close, COALESCE(reference_close, after_hours_close, close) AS close, COALESCE(reference_session, CASE WHEN after_hours_close IS NOT NULL THEN 'post_market' ELSE 'regular' END) AS reference_session FROM price_bars
                    WHERE symbol IN ({placeholders2}) AND timeframe='1d'
                    ORDER BY symbol, date DESC''',
                symbols,
            ).fetchall()
        for pr in price_rows:
            latest_prices.setdefault(pr["symbol"], {"latest_price_date": pr["date"], "latest_close": pr["close"], "regular_close": pr["regular_close"], "after_hours_close": pr["after_hours_close"], "reference_session": pr["reference_session"]})
    items=[]
    for r in rows:
        payload=decode_recommendation_payload(r["payload_json"])
        price = latest_prices.get(r["symbol"], {})
        items.append({
            "run_at": r["run_at"],
            "symbol": r["symbol"],
            "name": payload.get("name"),
            "market": r["market"],
            "action": r["action"],
            "score": r["score"],
            "strategy_id": r["strategy_id"],
            "latest_close": price.get("latest_close"),
            "latest_price_date": price.get("latest_price_date"),
            "regular_close": price.get("regular_close"),
            "after_hours_close": price.get("after_hours_close"),
            "reference_session": price.get("reference_session"),
            "target_1": r["target_1"],
            "stop_reference": r["stop_reference"],
            "confidence_grade": r["confidence_grade"],
            "action_label": payload.get("action_label"),
            "recommendation_reason": payload.get("recommendation_reason"),
            "risk_notes": payload.get("risk_notes") or [],
        })
    by_symbol={}
    for item in items:
        sym=item["symbol"]
        stats=by_symbol.setdefault(sym,{"symbol":sym,"name":item.get("name"),"market":item.get("market"),"count":0,"latest_score":None,"latest_action":None,"latest_run_at":None,"first_run_at":item.get("run_at"),"last_strategy_id":None})
        stats["count"] += 1
        stats["first_run_at"] = item.get("run_at")
        if stats["latest_run_at"] is None or item.get("run_at") > stats["latest_run_at"]:
            stats["latest_run_at"] = item.get("run_at")
            stats["latest_score"] = item.get("score")
            stats["latest_action"] = item.get("action")
            stats["last_strategy_id"] = item.get("strategy_id")
    latest_path = Path("/tmp/recommendations_latest.json")
    latest_changes = None
    if latest_path.exists():
        try:
            latest_changes = json.loads(latest_path.read_text(encoding="utf-8")).get("recommendation_changes")
        except json.JSONDecodeError:
            latest_changes = None
    return {
        "runs": run_ats,
        "items": items,
        "by_symbol": sorted(by_symbol.values(), key=lambda x: (x.get("latest_run_at") or "", x.get("latest_score") or 0), reverse=True),
        "latest_changes": latest_changes,
        "summary": {"run_count": len(run_ats), "item_count": len(items), "symbol_count": len(by_symbol)},
    }


@app.get("/api/recommendations/outcomes")
def get_recommendation_outcomes(
    limit: int = Query(default=500, ge=1, le=5000),
    symbol: str | None = None,
    horizon_days: int | None = Query(default=None, ge=1, le=252),
) -> dict:
    return {
        "items": list_recommendation_outcomes(limit=limit, symbol=symbol, horizon_days=horizon_days),
        "summary": recommendation_outcome_summary(),
    }


@app.get("/api/recommendations/daily-outcomes")
def get_recommendation_daily_outcomes(
    limit: int = Query(default=500, ge=1, le=5000),
    symbol: str | None = None,
    market: str | None = None,
    compact: bool = Query(default=False),
) -> dict:
    items = list_recommendation_daily_outcomes(limit=limit, symbol=symbol, market=market, compact=compact)
    summary = recommendation_daily_outcome_summary()
    summary["items_returned"] = len(items)
    summary["compact"] = bool(compact)
    return {"items": items, "summary": summary}


@app.get("/api/recommendations/evaluation-outcomes")
def get_recommendation_evaluation_outcomes(
    limit: int = Query(default=500, ge=1, le=5000),
    symbol: str | None = None,
    market: str | None = None,
    compact: bool = Query(default=False),
) -> dict:
    items = list_recommendation_evaluation_outcomes(limit=limit, symbol=symbol, market=market, compact=compact)
    names = get_symbol_names().get("names") or {}
    for item in items:
        sym = str(item.get("symbol") or "").strip().upper()
        if sym and (not item.get("name") or item.get("name") == sym):
            item["name"] = names.get(sym) or display_name(sym)
    summary = recommendation_evaluation_outcome_summary()
    summary["items_returned"] = len(items)
    summary["compact"] = bool(compact)
    return {"items": items, "summary": summary}


def artifact_key_from_path(path: str) -> str:
    return Path(path).name.removesuffix(".json")


def db_artifact_is_fresh(target: Path, payload: dict) -> bool:
    # latest_artifacts is now the authoritative latest-state store. /tmp and
    # static JSON files are compatibility mirrors. If a runtime mirror is newer
    # than the DB row, prefer the mirror so stale DB rows cannot shadow the
    # current agent output.
    if target.exists():
        try:
            db_updated = datetime.fromisoformat(str(payload.get("_db_updated_at")).replace("Z", "+00:00"))
            if db_updated.tzinfo is None:
                db_updated = db_updated.replace(tzinfo=timezone.utc)
            file_updated = datetime.fromtimestamp(target.stat().st_mtime, timezone.utc)
            return db_updated >= file_updated
        except Exception:
            return True
    return True


def read_tmp_json(path: str, fallback: dict, *, prefer_db: bool = True) -> dict:
    target = Path(path)
    db_payload = latest_artifact(artifact_key_from_path(path)) if prefer_db else None
    if db_payload is not None and db_artifact_is_fresh(target, db_payload):
        return db_payload
    paths = [target]
    if target.is_absolute() and target.parent == Path("/tmp"):
        paths.extend([Path("state/latest") / target.name, Path("static") / target.name])
    for candidate in paths:
        if not candidate.exists():
            continue
        try:
            data = json.loads(candidate.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "static" in candidate.parts:
                data = dict(data)
                data.setdefault("_artifact_warning", {"type": "static_fallback", "path": str(candidate)})
            return data
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=500, detail=f"Invalid {candidate.name}: {exc}") from exc
    return db_payload if db_payload is not None else fallback


def read_compact_or_full(compact_path: str, full_path: str, fallback: dict, label: str, detail: str = "compact") -> dict:
    if detail == "full":
        return read_tmp_json(full_path, fallback, prefer_db=False)
    data = read_tmp_json(compact_path, {})
    if data:
        return data
    data = read_tmp_json(full_path, fallback)
    if isinstance(data, dict):
        data = dict(data)
        data["_compact_missing"] = compact_path
        data["_detail"] = "full_fallback"
    return data


DOMAIN_SUPERVISOR_ARTIFACTS = {
    "executive_director": "/tmp/executive_director_latest.json",
    "data_steward": "/tmp/data_steward_latest.json",
    "market_context_director": "/tmp/market_context_director_latest.json",
    "strategy_director": "/tmp/strategy_director_latest.json",
    "fund_director": "/tmp/fund_director_latest.json",
    "recommendation_desk_lead": "/tmp/recommendation_desk_lead_latest.json",
    "governance_director": "/tmp/governance_director_latest.json",
}


def latest_domain_supervisors(seed: dict | None = None) -> dict:
    supervisors = dict(seed or {})
    summary = read_tmp_json("/tmp/research_org_suborg_summary_latest.json", {})
    summary_rows = (summary.get("domain_supervisors") or {}) if isinstance(summary, dict) else {}
    for key, row in summary_rows.items():
        supervisors[key] = prefer_newer_supervisor(supervisors.get(key) or {}, row or {})
    for key, path in DOMAIN_SUPERVISOR_ARTIFACTS.items():
        supervisors[key] = prefer_newer_supervisor(supervisors.get(key) or {}, read_tmp_json(path, {}))
    return supervisors


def compact_recommendation_response(data: dict, limit: int = 20) -> dict:
    aggregation_known = recommendation_aggregation(data)['aggregation_status'] == 'ok'
    try:
        limit = int(limit)
    except Exception:
        limit = 20
    items = data.get("items") or []
    primary_symbols = {
        str(item.get("symbol") or "").strip()
        for item in items
        if isinstance(item, dict) and item.get("symbol")
    }
    research_watch_items = []
    seen_watch_symbols = set()
    for item in data.get("research_watch_items") or []:
        if not isinstance(item, dict):
            continue
        symbol = str(item.get("symbol") or "").strip()
        if symbol and (symbol in primary_symbols or symbol in seen_watch_symbols):
            continue
        if symbol:
            seen_watch_symbols.add(symbol)
        research_watch_items.append(item)
    def card(item: dict) -> dict:
        return compact_recommendation_item(item)
    compact_items = [card(item) for item in items[:limit] if isinstance(item, dict)]
    compact_research_watch_items = []
    for item in research_watch_items[:limit]:
        if not isinstance(item, dict):
            continue
        safe_watch_item = dict(item)
        safe_watch_item.update({
            "action": "watch",
            "bucket": "research_watch",
            "recommendation_bucket": "research_watch",
            "trade_eligible": False,
            "visibility_authority": "none",
        })
        watch_card = card(safe_watch_item)
        compact_research_watch_items.append(watch_card)
    trade_eligible_count = sum(1 for item in items if isinstance(item, dict) and item.get("trade_eligible") is True)
    surface = data.get("recommendation_surface") or data.get("recommendation_surface_state") or {}
    all_visible = compact_items + compact_research_watch_items
    primary_blocker = next(
        (
            row.get("decision_brief", {}).get("primary_blocker")
            for row in all_visible
            if row.get("decision_brief", {}).get("primary_blocker")
        ),
        {"code": surface.get("reason") or "no_trade_authority", "label": "현재 paper 매수 승인 후보가 없습니다."},
    )
    market_regime = next((row.get("market_regime_label") for row in all_visible if row.get("market_regime_label")), None)
    price_asof = max((str(row.get("latest_price_date") or "") for row in all_visible), default="") or None
    return {
        "run_at": data.get("run_at"),
        "status": data.get("status") or ("ok" if aggregation_known else "unknown"),
        "aggregation_status": "ok" if aggregation_known else "unknown",
        "item_count": len(items) if aggregation_known else None,
        "market_counts": data.get("market_counts"),
        "active_strategy_count": data.get("active_strategy_count"),
        "effective_strategy_count": data.get("effective_strategy_count"),
        "repair_active_strategy_count": data.get("repair_active_strategy_count"),
        "bucket_counts": {
            **{k: sum(1 for r in items if r.get("recommendation_bucket") == k) for k in ("approved", "watch", "rejected")},
            "research_watch": len(research_watch_items),
        },
        "recommendation_changes": data.get("recommendation_changes"),
        "aggregate_quality_notes": data.get("aggregate_quality_notes"),
        "items": compact_items,
        "research_watch_items": compact_research_watch_items,
        "research_watch_count": len(research_watch_items) if aggregation_known else None,
        "visible_item_count": len(items) + len(research_watch_items) if aggregation_known else None,
        "items_limit": limit,
        "visibility_policy": "research_watch_is_display_only_and_has_no_trade_authority",
        "decision_state": {
            "schema": "paper_trader.recommendation_decision_state.v1",
            "state": (surface.get("state") or ("paper_candidates_available" if trade_eligible_count else "safe_abstention")) if aggregation_known else "unknown",
            "reason": (surface.get("reason") or ("paper_candidates_available" if trade_eligible_count else "no_trade_eligible_recommendations")) if aggregation_known else "recommendation_aggregation_unavailable",
            "authority_state": "paper_review_only" if trade_eligible_count else "none",
            "authority_label": "Paper 검토 후보 있음 · 증권사 주문 권한 없음" if trade_eligible_count else "현재 매수 권한 없음 · 증권사 주문 권한 없음",
            "trade_eligible_count": trade_eligible_count if aggregation_known else None,
            "research_watch_count": len(compact_research_watch_items) if aggregation_known else None,
            "last_valid_at": data.get("last_ok_at"),
            "next_run_at": data.get("next_run_at"),
            "next_action": "추천 집계와 보호 조건 확인",
            "primary_blocker": primary_blocker,
            "market_regime": market_regime,
            "run_at": data.get("run_at"),
            "price_asof": price_asof,
            "paper_only": True,
        },
        "detail": "compact_generated",
        "artifact_refs": {"full": "/tmp/recommendations_latest.json"},
    }


@app.get("/api/research/recommendation-funnel/latest")
def get_latest_recommendation_funnel() -> dict:
    return read_tmp_json("/tmp/recommendation_funnel_latest.json", {"status": "not_run", "stages": [], "summary": {}})


@app.get("/api/research/portfolio-decision/latest")
def get_latest_portfolio_decision() -> JSONResponse:
    capacity = read_tmp_json("/tmp/kis_account_trade_capacity_private_latest.json", {}, prefer_db=False)
    if not capacity:
        morning = read_tmp_json("/tmp/morning_recommendation_report_latest.json", {}, prefer_db=False)
        capacity = capacity_from_morning_report(morning)
    recommendations = read_tmp_json("/tmp/recommendations_latest.json", {}, prefer_db=False)
    payload = build_portfolio_decision(capacity, recommendations)
    return JSONResponse(
        payload,
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


@app.get("/api/research/candidate-funnel/latest")
def get_latest_candidate_funnel_compat() -> dict:
    return get_latest_recommendation_funnel()


@app.get("/api/recommendations/calibration/latest")
def get_latest_recommendation_calibration() -> dict:
    return read_tmp_json("/tmp/recommendation_calibration_latest.json", {"status": "not_run", "sample_count": 0, "findings": [], "summary": {}})


@app.get("/api/recommendations/score-calibrator/latest")
def get_latest_recommendation_score_calibrator() -> dict:
    return read_tmp_json("/tmp/recommendation_score_calibrator_latest.json", {"status": "not_run", "models": {}, "summary": {}})


@app.get("/api/recommendations/selective-admission/latest")
def get_latest_selective_admission_gate() -> dict:
    return read_tmp_json("/tmp/selective_admission_gate_latest.json", {"status": "not_run", "items": [], "summary": {}})


@app.get("/api/recommendations/horizon-router/latest")
def get_latest_recommendation_horizon_router() -> dict:
    return read_tmp_json("/tmp/recommendation_horizon_router_latest.json", {"status": "not_run", "items": [], "summary": {}})


@app.get("/api/research/strategy/multiple-testing-guard/latest")
def get_latest_multiple_testing_guard() -> dict:
    return read_tmp_json("/tmp/multiple_testing_guard_latest.json", {"status": "not_run", "items": [], "summary": {}})


@app.get("/api/research/profit-improvement-monitor/latest")
def get_latest_profit_improvement_monitor() -> dict:
    return read_tmp_json("/tmp/profit_improvement_monitor_latest.json", {"status": "not_run", "source_health": [], "summary": {}})


@app.get("/api/research/universe")
def get_universe_members(limit: int = Query(default=1000, ge=1, le=1000), status: str | None = None) -> dict:
    return {"items": list_universe_members(limit=limit, status=status)}


def ensure_symbol_review_history(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS symbol_review_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_at TEXT NOT NULL,
            query TEXT NOT NULL,
            symbol TEXT NOT NULL,
            name TEXT,
            market TEXT,
            status TEXT,
            analysis_source TEXT,
            recommendation_hint TEXT,
            bars INTEGER,
            last_price REAL,
            validation_samples INTEGER,
            avg_excess_return_pct REAL,
            active_eval_action TEXT,
            active_eval_score REAL,
            payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_symbol_review_history_run_at ON symbol_review_history(run_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_symbol_review_history_symbol ON symbol_review_history(symbol, run_at)")


def save_symbol_review_history(packet: dict) -> None:
    active_eval = packet.get("active_evaluation") or {}
    contract = packet.get("contract") or {}
    trend = packet.get("trend") or {}
    validation = packet.get("validation") or {}
    with get_connection() as conn:
        ensure_symbol_review_history(conn)
        conn.execute(
            """
            INSERT INTO symbol_review_history
            (run_at, query, symbol, name, market, status, analysis_source, recommendation_hint, bars, last_price,
             validation_samples, avg_excess_return_pct, active_eval_action, active_eval_score, payload_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                packet.get("run_at"), packet.get("query"), packet.get("symbol"), packet.get("name"), packet.get("market"),
                contract.get("status"), packet.get("analysis_source"), packet.get("recommendation_hint"), trend.get("bars"), trend.get("last_price"),
                validation.get("samples"), validation.get("avg_excess_return_pct"), active_eval.get("action"), active_eval.get("score"),
                json.dumps(packet, ensure_ascii=False, sort_keys=True), utc_now(),
            ),
        )


@app.get("/api/research/symbol-review/history")
def get_symbol_review_history(limit: int = Query(default=30, ge=1, le=200), symbol: str | None = None) -> dict:
    with get_connection() as conn:
        ensure_symbol_review_history(conn)
        params: list = []
        where = ""
        if symbol:
            where = "WHERE symbol = ?"
            params.append(symbol.strip().upper())
        rows = conn.execute(
            f"""
            SELECT id, run_at, query, symbol, name, market, status, analysis_source, recommendation_hint, bars, last_price,
                   validation_samples, avg_excess_return_pct, active_eval_action, active_eval_score, payload_json
            FROM symbol_review_history
            {where}
            ORDER BY run_at DESC, id DESC
            LIMIT ?
            """,
            [*params, limit],
        ).fetchall()
    items=[]
    for r in rows:
        payload={}
        try:
            payload=json.loads(r["payload_json"] or "{}")
        except json.JSONDecodeError:
            payload={}
        items.append({
            "id": r["id"], "run_at": r["run_at"], "query": r["query"], "symbol": r["symbol"], "name": r["name"],
            "market": r["market"], "status": r["status"], "analysis_source": r["analysis_source"], "recommendation_hint": r["recommendation_hint"],
            "bars": r["bars"], "last_price": r["last_price"], "validation_samples": r["validation_samples"],
            "avg_excess_return_pct": r["avg_excess_return_pct"], "active_eval_action": r["active_eval_action"], "active_eval_score": r["active_eval_score"],
            "summary": payload.get("summary"), "action_counts": (payload.get("validation") or {}).get("action_counts") or {},
            # Include the stored review packet so the UI can reopen a prior review
            # without re-running bounded validation. Keep this endpoint capped by
            # limit<=200; normal monitor usage fetches <=20 rows.
            "payload": payload,
        })
    return {"items": items, "summary": {"item_count": len(items)}}


@app.get("/api/research/symbol-overview")
def get_symbol_overview(symbol: str, history_limit: int = Query(default=10, ge=1, le=50)) -> dict:
    resolved = resolve_symbol(symbol.strip())
    sym = resolved["symbol"].upper()
    try:
        history_limit = int(history_limit)
    except Exception:
        history_limit = 10
    members = list_universe_members(limit=1000)
    member = next((x for x in members if x.get("symbol") == sym), None)
    financial = latest_financial_quality(sym)
    disclosures = list_disclosure_events(limit=8, symbol=sym)
    disclosure_features = disclosure_feature_summary([sym], lookback_days=90).get(sym) or {}
    history = get_symbol_review_history(limit=history_limit, symbol=sym)
    signal = None
    signal_error = None
    try:
        with get_connection() as conn:
            signal = get_signal_payload(sym, conn)
    except HTTPException as exc:
        signal_error = exc.detail
    return {
        "symbol": sym,
        "name": resolved.get("name") or SYMBOL_NAMES.get(sym) or (member or {}).get("name") or sym,
        "resolved": resolved,
        "market": "KR" if sym.endswith((".KS", ".KQ")) else "US",
        "universe_member": member,
        "financial_quality": financial,
        "valuation": valuation_snapshot(sym, financial),
        "disclosure_features": disclosure_features,
        "recent_disclosures": disclosures,
        "price_signal": signal,
        "price_signal_error": signal_error,
        "history": history.get("items") or [],
    }


@app.get("/api/research/symbol-review")
def get_symbol_review(symbol: str, runs: int = Query(default=3, ge=1, le=10)) -> dict:
    sym = symbol.strip()
    if not sym:
        raise HTTPException(status_code=400, detail="symbol is required")
    resolved = resolve_symbol(sym)
    safe_symbol = resolved["symbol"].upper().replace("/", "_").replace(".", "_")
    output = Path(f"/tmp/symbol_review_{safe_symbol}_{os.getpid()}.json")
    cmd = [sys.executable, str(BASE_DIR / "tools" / "agents" / "symbol_review_agent.py"), "--symbol", sym, "--runs", str(runs), "--output", str(output)]
    proc = subprocess.run(cmd, cwd=BASE_DIR, text=True, capture_output=True, timeout=180)
    if proc.returncode != 0:
        raise HTTPException(status_code=500, detail={"error": "symbol review failed", "stderr": proc.stderr[-2000:], "stdout": proc.stdout[-2000:]})
    try:
        packet = json.loads(output.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=500, detail=f"Invalid symbol review file: {exc}") from exc
    save_symbol_review_history(packet)
    return packet


@app.post("/api/research/universe-member", status_code=201)
def upsert_research_universe_member(payload: UniverseMemberUpsertRequest) -> dict:
    resolved = resolve_symbol(payload.symbol.strip())
    sym = resolved["symbol"].upper()
    item_payload = dict(payload.payload or {})
    item_payload.update({
        "name": resolved.get("name"),
        "resolved": resolved,
        "source": item_payload.get("source") or "manual_symbol_review",
    })
    item = {
        "symbol": sym,
        "status": payload.status,
        "reason": payload.reason or item_payload.get("summary") or "manual symbol review handoff",
        "score": payload.score,
        "updated_at": utc_now(),
        "payload": item_payload,
    }
    result = upsert_universe_members([item])
    return {"ok": True, "result": result, "item": item}


@app.get("/api/research/curator/latest")
def get_latest_universe_curator() -> dict:
    path = Path("/tmp/universe_curator_latest.json")
    if not path.exists():
        return {"curator": None}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=500, detail=f"Invalid universe curator file: {exc}") from exc


@app.get("/api/research/scout/latest")
def get_latest_universe_scout() -> dict:
    path = Path("/tmp/universe_scout_latest.json")
    if not path.exists():
        return {"scout": None}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=500, detail=f"Invalid universe scout file: {exc}") from exc






def compact_fund_row(row: dict) -> dict:
    keys = [
        "id", "fund_id", "style", "source", "tier", "tier_label", "generation", "parent_id",
        "age_days", "age", "days_alive", "lifetime_days", "created_at", "start_date", "first_trade_date", "inception_date",
        "current_asset", "equity", "asset", "return_pct", "mdd_pct", "current_drawdown_pct",
        "quality_after_duplicate_penalty", "pre_duplicate_quality_score", "longevity_adjusted_quality_score",
        "fund_quality_score", "quality_score",
        "ranking_eligible", "admission_eligible", "admission_status", "fund_lifecycle_status",
        "visibility_authority", "visibility_lane",
        "retire_decision", "retirement_stage", "score", "policy",
        "position_count", "trade_count", "cash_buffer", "risk_per_trade", "max_symbol_exposure_pct", "score_min",
        "target_pct", "stop_pct", "total_costs", "pyramid_enabled", "average_down_enabled", "scale_out_enabled", "trailing_stop_enabled",
        "allowed_strategy_roles", "strategy_mix", "strategy_effectiveness", "admission_metrics", "admission_reasons", "reasons", "reason",
    ]
    return {key: row.get(key) for key in keys if key in row}


def compact_fund_performance_response(data: dict, limit: int = 40) -> dict:
    rows = data.get("evaluations") or data.get("funds") or []
    compact_rows = [compact_fund_row(row) for row in rows[: max(1, min(int(limit or 40), 100))] if isinstance(row, dict)]
    summary = dict(data.get("summary") or {})
    top = summary.get("top_fund")
    if isinstance(top, dict):
        summary["top_fund"] = compact_fund_row(top)
    return {
        "status": data.get("status") or "ok",
        "run_at": data.get("run_at"),
        "summary": summary,
        "fund_count": data.get("fund_count") or len(rows),
        "ranking_eligible_count": data.get("ranking_eligible_count"),
        "hidden_no_admission_fund_count": data.get("hidden_no_admission_fund_count"),
        "warnings": data.get("warnings") or [],
        "next_actions": data.get("next_actions") or [],
        "strategy_role_quality": (data.get("strategy_role_quality") or [])[:20],
        "style_strategy_role_quality": (data.get("style_strategy_role_quality") or [])[:20],
        "evaluations": compact_rows,
        "items_limit": len(compact_rows),
        "detail": "compact_generated",
        "artifact_refs": {"full": "/tmp/fund_performance_evaluator_latest.json"},
    }


def compact_fund_registry_response(data: dict, limit: int = 40) -> dict:
    rows = data.get("funds") or []
    def compact_list(items, n=12):
        return [compact_fund_row(row) for row in (items or [])[:n] if isinstance(row, dict)]
    compact_rows = compact_list(rows, max(1, min(int(limit or 40), 100)))
    validating_source = "validating_funds"
    validating_rows = data.get("validating_funds") or []
    if not validating_rows:
        validating_source = "all_current_funds_non_admitted_fallback"
        validating_rows = [
            row for row in (data.get("all_current_funds") or [])
            if (
                isinstance(row, dict)
                and row.get("admission_eligible") is not True
                and str(row.get("fund_lifecycle_status") or "").lower() not in {"retired", "retirement_complete"}
            )
        ]
    admitted_ids = {
        str(row.get("id") or row.get("fund_id") or "").strip()
        for row in rows
        if isinstance(row, dict) and (row.get("id") or row.get("fund_id"))
    }
    safe_validating_rows = []
    seen_validating_ids = set()
    for row in validating_rows:
        if not isinstance(row, dict):
            continue
        fund_id = str(row.get("id") or row.get("fund_id") or "").strip()
        if fund_id and (fund_id in admitted_ids or fund_id in seen_validating_ids):
            continue
        if fund_id:
            seen_validating_ids.add(fund_id)
        safe_row = dict(row)
        safe_row.update({
            "admission_eligible": False,
            "ranking_eligible": False,
            "visibility_authority": "none",
            "visibility_lane": "validating",
        })
        safe_validating_rows.append(safe_row)
    compact_validating_rows = compact_list(safe_validating_rows, max(1, min(int(limit or 40), 100)))
    return {
        "status": data.get("status") or "ok",
        "run_at": data.get("run_at"),
        "fund_count": data.get("fund_count") or len(rows),
        "display_fund_count": data.get("display_fund_count"),
        "admission_eligible_count": data.get("admission_eligible_count"),
        "d3y_validating_fund_count": data.get("d3y_validating_fund_count"),
        "replacement_seed_fund_count": data.get("replacement_seed_fund_count"),
        "hidden_no_admission_fund_count": data.get("hidden_no_admission_fund_count"),
        "fund_lifecycle_queues": data.get("fund_lifecycle_queues") or {},
        "replacement_plan": data.get("replacement_plan") or {},
        "admission_policy": data.get("admission_policy") or {},
        "summary": data.get("summary") or {},
        "funds": compact_rows,
        "validating_funds": compact_validating_rows,
        "validating_fund_count": len(safe_validating_rows),
        "validating_funds_source": validating_source,
        "retirement_candidates": compact_list(data.get("retirement_candidates"), 12),
        "visibility_policy": "validating_funds_are_display_only_and_excluded_from_league_ranking",
        "detail": "compact_generated",
        "artifact_refs": {"full": "/tmp/fund_registry_latest.json"},
    }


def find_fund_detail(fund_id: str) -> dict | None:
    target = str(fund_id or "").strip()
    if not target:
        return None
    for path, keys in [
        ("/tmp/fund_performance_evaluator_latest.json", ("evaluations",)),
        ("/tmp/fund_registry_latest.json", ("funds", "validating_funds", "all_current_funds")),
    ]:
        data = read_tmp_json(path, {}, prefer_db=False)
        for key in keys:
            for row in data.get(key) or []:
                if isinstance(row, dict) and str(row.get("id") or row.get("fund_id") or "") == target:
                    return row
    return None

@app.get("/api/research/fund/performance/latest")
def get_latest_fund_performance(
    detail: str = Query(default="compact", pattern="^(compact|full)$"),
    limit: int = Query(default=40, ge=1, le=100),
) -> dict:
    data = read_tmp_json("/tmp/fund_performance_evaluator_latest.json", {"status": "not_run", "evaluations": []}, prefer_db=False)
    if detail == "full":
        return data
    return compact_fund_performance_response(data, limit=limit)


@app.get("/api/research/fund/performance/{fund_id}")
def get_fund_performance_detail(fund_id: str) -> dict:
    row = find_fund_detail(fund_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Fund not found")
    return row


@app.get("/api/research/fund/registry/latest")
def get_latest_fund_registry(
    detail: str = Query(default="compact", pattern="^(compact|full)$"),
    limit: int = Query(default=40, ge=1, le=100),
) -> dict:
    data = read_tmp_json("/tmp/fund_registry_latest.json", {"status": "not_run", "funds": []}, prefer_db=False)
    if detail == "full":
        return data
    return compact_fund_registry_response(data, limit=limit)



@app.get("/api/research/fund/admission-replay/latest")
def get_latest_fund_admission_replay() -> dict:
    return read_latest_tmp_json("fund_admission_replay_latest.json", {"status": "not_run", "funds": []}, "fund admission replay")



def read_latest_json_any(paths: list[Path], empty: dict, label: str) -> dict:
    for path in paths:
        if not path.exists():
            continue
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=500, detail=f"Invalid {label} file: {exc}") from exc
    return empty


def read_latest_tmp_json(filename: str, empty: dict, label: str, *, static_fallback: bool = True) -> dict:
    return read_tmp_json(str(Path("/tmp") / filename), empty, prefer_db=True)


@app.get("/api/research/fund/consensus/latest")
def get_latest_fund_consensus() -> dict:
    return read_latest_tmp_json("fund_consensus_latest.json", {"items": [], "symbol_consensus": []}, "fund consensus")


@app.get("/api/research/fund/recommendation-consensus/latest")
def get_latest_fund_recommendation_consensus() -> dict:
    return read_latest_tmp_json("fund_recommendation_consensus_latest.json", {"items": []}, "fund recommendation consensus")


@app.get("/api/research/fund/trades/latest")
def get_latest_fund_trades() -> dict:
    data = read_latest_tmp_json("fund_trade_history_latest.json", {"items": []}, "fund trade history")
    if data.get("items"):
        return data
    replay = read_latest_tmp_json("paper_fund_price_replay_latest.json", {}, "paper fund price replay")
    trades = replay.get("trades") or []
    if trades:
        return {
            "run_at": replay.get("run_at"),
            "source": "paper_fund_price_replay_latest",
            "cost_model": replay.get("cost_model"),
            "items": trades[-500:],
        }
    return data


@app.get("/api/recommendations/market-context/latest")
def get_latest_recommendation_market_context() -> dict:
    return read_latest_tmp_json("recommendation_market_context_latest.json", {"items": []}, "recommendation market context")


@app.get("/api/research/fund/org/latest")
def get_latest_fund_org_summary() -> dict:
    # Single fund sub-organization contract for UI/API consumers. Prefer the
    # pipeline-generated /tmp artifact; fall back to static for no-restart deployments.
    for path in (Path("/tmp/fund_suborg_summary_latest.json"), Path("/tmp/fund_org_summary_latest.json"), Path("static/fund_suborg_summary_latest.json"), Path("static/fund_org_summary_latest.json")):
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise HTTPException(status_code=500, detail=f"Invalid fund org summary file: {exc}") from exc
    pipe = Path("/tmp/research_pipeline_latest.json")
    if pipe.exists():
        try:
            payload = json.loads(pipe.read_text(encoding="utf-8"))
            return {"run_at": payload.get("run_at"), "source": "research_pipeline_latest", "fund_org_summary": payload.get("fund_org_summary") or {}}
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=500, detail=f"Invalid research pipeline file: {exc}") from exc
    return {"status": "not_run"}


@app.get("/api/research/org/orchestrator/latest")
def get_latest_research_org_orchestrator() -> dict:
    path = Path("/tmp/research_org_orchestrator_latest.json")
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=500, detail=f"Invalid research org orchestrator file: {exc}") from exc
    return latest_research_org_report("orchestrator_run") or {"status": "not_run"}


@app.get("/api/research/pipeline/latest")
def get_latest_research_pipeline(
    detail: str = Query(default="compact", pattern="^(compact|full)$"),
) -> dict:
    if not isinstance(detail, str):
        detail = "compact"
    full = read_tmp_json("/tmp/research_pipeline_latest.json", latest_research_org_report("research_pipeline") or {"status": "not_run"})
    if isinstance(full.get('payload'), dict):
        full = dict(full['payload'])
    previous = read_tmp_json("/tmp/research_pipeline_status.json", {})
    model = build_pipeline_state(full, previous)
    # A compact context from another run is never combined with this run's result.
    payload = dict(full)
    if detail == "compact":
        compact = read_tmp_json("/tmp/context_goal_latest.json", {})
        if compact.get("status_version") == full.get("status_version") and full.get("status_version"):
            payload = dict(compact)
        else:
            payload.pop("steps", None)
    payload = apply_pipeline_state(payload, model)
    payload['shadow_recommendations_summary'] = historical_summary(load_pipeline_config(), 'shadow_recommendations', payload.get('shadow_recommendations_summary') or {})
    payload["domain_supervisors"] = latest_domain_supervisors(payload.get("domain_supervisors") or {})
    return payload


@app.get("/api/research/local-llm-delegation/latest")
def get_latest_local_llm_delegation() -> dict:
    return read_compact_or_full(
        "/tmp/local_llm_delegation_latest.json",
        "/tmp/context_goal_latest.json",
        {"status": "not_run"},
        "local LLM delegation",
    )


@app.get("/api/research/domain-supervisors/latest")
def get_latest_domain_supervisors() -> dict:
    supervisors = latest_domain_supervisors()
    return {"status": "ok" if supervisors else "not_run", "domain_supervisors": supervisors}


@app.get("/api/research/org/evaluation/latest")
def get_latest_research_org_evaluation() -> dict:
    path = Path("/tmp/research_org_evaluation_latest.json")
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=500, detail=f"Invalid research org evaluation file: {exc}") from exc
    return latest_research_org_report("org_evaluation") or {"status": "not_run"}


def build_org_brief(
    pipeline: dict,
    recommendations: dict,
    evaluation: dict,
    guardian: dict,
    architecture: dict,
    suborg: dict,
    integrity: dict,
    provenance: dict,
) -> dict:
    """Compose independent axes from the same versioned pipeline state."""
    model = pipeline.get("state_model") or build_pipeline_state(pipeline)
    result = model["result"]
    runtime_known = result["required_gates"] == "passed" and result["safety"] == "passed"
    rec_known = recommendation_aggregation(recommendations)['aggregation_status'] == 'ok'
    steps = pipeline.get("steps") or []
    required_failures = sum(1 for row in steps if row.get("required") is not False and (row.get("process_status") == "failed" if row.get("process_status") else (row.get("status") in {"failed", "failed_required", "error"} or (isinstance(row.get("returncode"), int) and row.get("returncode") != 0))))
    required_degraded = sum(1 for row in steps if row.get("required") is not False and row.get("status") == "degraded")
    writer_unexpected = int((pipeline.get("runtime_writer_summary") or {}).get("unexpected_count") or 0)
    integrity_summary = integrity.get("summary") or {}
    integrity_problems = int(integrity_summary.get("problem_count") or 0)
    runtime_bad = model["status"] in {"failed", "partial"} or result["required_gates"] == "blocked" or result["safety"] == "blocked" or writer_unexpected > 0 or integrity_problems > 0

    rec_items = recommendations.get("items") or []
    watch_items = recommendations.get("research_watch_items") or []
    trade_eligible = sum(1 for row in rec_items if isinstance(row, dict) and row.get("trade_eligible") is True)
    surface = recommendations.get("recommendation_surface") or {}
    authority_state = "unknown" if not rec_known else ("paper_candidate_available" if trade_eligible else ("research_only" if watch_items else "abstained"))

    value_chain = {}
    for review in architecture.get("reviews") or []:
        candidate = (review.get("evidence") or {}).get("value_chain_performance") or {}
        if candidate:
            value_chain = candidate
            break
    complete_count = int(value_chain.get("complete_count") or 0)
    avg_excess = value_chain.get("avg_excess_pct")
    outcome_state = "insufficient" if not complete_count else ("negative_observed" if float(avg_excess or 0) < 0 else "positive_observed")

    summary = guardian.get("summary") or {}
    classified = guardian.get("classified_findings") or []
    manual_rows = [row for row in classified if row.get("class") == "manual_review"]
    action_rows = []
    for kind, rows in (
        ("action_queue", guardian.get("action_queue") or []),
        ("patch_proposal", guardian.get("patch_proposals") or []),
        ("approval_required", guardian.get("approval_required") or []),
        ("manual_review", manual_rows),
    ):
        for row in rows:
            action_rows.append({"kind": kind, **row})
    watch_rows = [{"kind": "observe", **row} for row in classified if row.get("class") == "observe"]
    seen = set()
    actions = []
    for index, row in enumerate(action_rows):
        key = row.get("id") or row.get("finding_key") or row.get("title") or row.get("action") or row.get("area") or ('anonymous', index)
        if key in seen:
            continue
        seen.add(key)
        actions.append(row)

    queue = queue_state(guardian, actions)
    approvals = approval_counts(guardian)
    provenance_summary = provenance.get("summary") or {}
    blocked_funds = int(((pipeline.get("fund_org_summary") or {}).get("registry") or {}).get("admission_blocked_count") or 0)
    if not blocked_funds:
        blocked_funds = 30 if provenance.get("gate_status") == "blocked_pending_complete_replay_date_coverage" else 0
    coverage = None
    for row in (suborg.get("suborgs") or {}).values():
        if isinstance(row, dict) and (row.get("summary") or {}).get("validation_coverage_pct") is not None:
            coverage = (row.get("summary") or {}).get("validation_coverage_pct")
            break
    bottlenecks = []
    if blocked_funds or provenance.get("gate_status", "").startswith("blocked"):
        bottlenecks.append({"id": "fund_source_integrity", "kind": "systemic", "state": "blocked", "impact": "decision_authority", "title": "Fund PIT source integrity", "metric": f"{blocked_funds or '전체'} fund 차단", "next_condition": "공식 과거 구성종목 스냅샷 수집과 replay-date coverage 통과", "owner": "fund/data"})
    if complete_count and float(avg_excess or 0) < 0:
        bottlenecks.append({"id": "negative_value_chain", "kind": "quality", "state": "control_active", "impact": "outcome_quality", "title": "완료 추천 초과수익 음수", "metric": f"n={complete_count} · excess {float(avg_excess):.2f}%", "next_condition": "OOS/ablation에서 양의 초과 decision value 확인", "owner": "validation/governance"})
    if coverage is not None and float(coverage) < 25:
        bottlenecks.append({"id": "validation_coverage", "kind": "capacity", "state": "observing", "impact": "outcome_quality", "title": "검증 커버리지 부족", "metric": f"{float(coverage):.1f}% / gate 25%", "next_condition": "검증 coverage gate 충족", "owner": "strategy/validation"})

    domains = []
    domain_map = {"data_office": "data", "market_intelligence": "market", "market_context_desk": "market", "strategy_lab": "strategy", "fund_lab": "fund", "fund_research_desk": "fund", "recommendation_desk": "recommendation", "governance_office": "governance"}
    for key, row in (suborg.get("suborgs") or {}).items():
        domains.append({"id": domain_map.get(key, key), "state": row.get("status") or row.get("director_status") or "unknown", "headline": (row.get("summary") or {}).get("director_bottleneck") or row.get("purpose") or key, "last_run": row.get("run_at") or suborg.get("run_at")})
    for domain in domains:
        if domain["id"] == "governance":
            domain["health_summary"] = "건강점수 {} · 무결성 문제 {}".format(evaluation.get("health_score", "미확인"), (integrity.get("summary") or {}).get("problem_count", "미확인"))
    return {
        "schema": "paper_trader.org_brief.v1",
        "state_model": model, "status_version": model["status_version"], "queue_state": queue, "storage": pipeline.get("storage") or {},
        "run_at": pipeline.get("run_at") or suborg.get("run_at"),
        "mode": "paper_only",
        "headline": {"state": "unknown" if not runtime_known and not runtime_bad else "attention" if runtime_bad else ("safe_abstention" if not trade_eligible else "paper_candidates"), "text": "실행 상태 미확인" if not runtime_known and not runtime_bad else "실행 점검 필요" if runtime_bad else ("실행은 정상, 현재 매수 권한 없음" if not trade_eligible else "실행 정상, paper 검토 후보 있음")},
        "axes": [
            {"id": "runtime", "state": "attention" if runtime_bad else ("healthy" if runtime_known else "unknown"), "tone": "bad" if runtime_bad else ("good" if runtime_known else "neutral"), "headline": "필수 실행 점검 필요" if runtime_bad else ("필수 실행 정상" if runtime_known else "필수 실행 미확인"), "metrics": {"agents": len(steps), "failures": required_failures, "required_degraded": required_degraded, "writer_unexpected": writer_unexpected, "integrity_problems": integrity_problems}},
            {"id": "decision_authority", "state": authority_state, "tone": "info", "headline": "추천 집계 미확인" if not rec_known else "Paper 검토 후보 있음" if trade_eligible else "매수 권한 없음", "metrics": {"trade_eligible": trade_eligible if rec_known else None, "research_watch": len(watch_items) if rec_known else None, "surface_reason": surface.get("reason")}},
            {"id": "outcome_quality", "state": outcome_state, "tone": "bad" if outcome_state == "negative_observed" else ("good" if outcome_state == "positive_observed" else "neutral"), "headline": "완료 표본 초과수익 음수" if outcome_state == "negative_observed" else ("완료 표본 초과수익 양수" if outcome_state == "positive_observed" else "완료 표본 부족"), "metrics": {"complete_count": complete_count, "avg_return_pct": value_chain.get("avg_return_pct"), "avg_excess_pct": avg_excess, "target_hit_rate_pct": value_chain.get("target_hit_rate_pct"), "causal_attribution": "not_identified"}},
            {"id": "work_queue", "state": queue["state"], "tone": "neutral" if queue["count"] is None else "warn" if actions else "good", "headline": "작업 대기 미확인" if queue["count"] is None else f"실제 대기 {queue['count']}", "metrics": {"open": queue["count"], "manual_review": len(manual_rows) if queue["count"] is not None else None, "approval": approvals["ledger_pending_approval_count"], **approvals}},
        ],
        "bottlenecks": bottlenecks[:3],
        "actions": actions,
        "watches": watch_rows,
        "domains": domains[:6],
        "freshness": {"pipeline": pipeline.get("run_at"), "evaluation": evaluation.get("run_at"), "guardian": guardian.get("run_at"), "suborg": suborg.get("run_at"), "provenance": provenance.get("run_at")},
        "invariants": {"paper_only": True, "broker_order_authority": False},
    }


@app.get("/api/research/org/brief/latest")
def get_latest_org_brief() -> dict:
    return build_org_brief(
        get_latest_research_pipeline(detail="full"),
        read_tmp_json("/tmp/recommendations_latest.json", {}),
        read_tmp_json("/tmp/research_org_evaluation_latest.json", {}),
        read_tmp_json("/tmp/org_improvement_guardian_latest.json", {}),
        read_tmp_json("/tmp/org_architecture_review_latest.json", {}),
        read_tmp_json("/tmp/research_org_suborg_summary_latest.json", {}),
        read_tmp_json("/tmp/paper_trader_integrity_latest.json", {}),
        read_tmp_json("/tmp/fund_universe_provenance_latest.json", {}),
    )


@app.get("/api/research/org/improvement-guardian/latest")
def get_latest_org_improvement_guardian() -> dict:
    path = Path("/tmp/org_improvement_guardian_latest.json")
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=500, detail=f"Invalid org improvement guardian file: {exc}") from exc
    return {"status": "not_run"}


@app.get("/api/research/org/improvement-ledger/latest")
def get_latest_org_improvement_ledger() -> dict:
    return read_tmp_json("/tmp/org_improvement_ledger_latest.json", {"status": "not_run", "items": [], "summary": {}})


@app.get("/api/research/org/architecture/latest")
def get_latest_org_architecture_review() -> dict:
    path = Path("/tmp/org_architecture_review_latest.json")
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=500, detail=f"Invalid org architecture review file: {exc}") from exc
    return {"status": "not_run"}


@app.get("/api/research/market-mover-seed/latest")
def get_latest_market_mover_seed() -> dict:
    path = Path("/tmp/market_mover_seed_latest.json")
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=500, detail=f"Invalid market mover seed file: {exc}") from exc
    return {"status": "not_run"}


@app.get("/api/research/market-shock/latest")
def get_latest_market_shock_mover_scout() -> dict:
    return read_tmp_json("/tmp/market_shock_mover_scout_latest.json", {"status": "not_run"})


@app.get("/api/research/theme-spillover/latest")
def get_latest_theme_spillover_backtest() -> dict:
    path = Path("/tmp/theme_spillover_backtest_latest.json")
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=500, detail=f"Invalid theme spillover backtest file: {exc}") from exc
    return {"status": "not_run"}


@app.get("/api/research/integrity/latest")
def get_latest_paper_trader_integrity() -> dict:
    path = Path("/tmp/paper_trader_integrity_latest.json")
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=500, detail=f"Invalid paper trader integrity file: {exc}") from exc
    return {"status": "not_run"}


@app.get("/api/research/data-quality/latest")
def get_latest_data_quality() -> dict:
    path = Path("/tmp/data_quality_latest.json")
    if not path.exists():
        return {"status": "not_run"}
    return json.loads(path.read_text(encoding="utf-8"))


@app.get("/api/research/strategy-pruner/latest")
def get_latest_strategy_pruner() -> dict:
    path = Path("/tmp/strategy_novelty_pruner_latest.json")
    if not path.exists():
        return {"status": "not_run"}
    return json.loads(path.read_text(encoding="utf-8"))


@app.get("/api/research/regime/latest")
def get_latest_regime_segmentation() -> dict:
    path = Path("/tmp/regime_segmentation_latest.json")
    if not path.exists():
        return {"status": "not_run"}
    return json.loads(path.read_text(encoding="utf-8"))


@app.get("/api/research/org/latest")
def get_latest_research_org() -> dict:
    # Compatibility endpoint. The old implementation read /tmp/stock_research_org_latest.json,
    # which belongs to the retired research_org_run flow and can be stale/missing. Keep the
    # route alive, but derive it from the current 15-minute pipeline snapshot.
    path = Path("/tmp/research_pipeline_latest.json")
    if path.exists():
        try:
            pipe = json.loads(path.read_text(encoding="utf-8"))
            domain_supervisors = latest_domain_supervisors(pipe.get("domain_supervisors") or {})
            return {
                "status": pipe.get("status") or "not_run",
                "source": "research_pipeline_latest",
                "run_at": pipe.get("run_at"),
                "summary": pipe.get("summary"),
                "steps": pipe.get("steps") or [],
                "after": pipe.get("after") or {},
                "fund_org_summary": pipe.get("fund_org_summary") or {},
                "recommendations_summary": pipe.get("recommendations_summary") or {},
                "domain_supervisors": domain_supervisors,
                "suborg_summary": read_tmp_json("/tmp/research_org_suborg_summary_latest.json", {}),
                "next_actions": pipe.get("next_actions") or [],
            }
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=500, detail=f"Invalid research pipeline file: {exc}") from exc
    return latest_research_org_report("research_pipeline") or {"status": "not_run", "source": "research_pipeline_latest"}


@app.get("/api/research/stock/latest")
def get_latest_stock_research() -> dict:
    path = Path("/tmp/stock_research_latest.json")
    if not path.exists():
        return {"research": None}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=500, detail=f"Invalid stock research file: {exc}") from exc


@app.get("/api/disclosures")
def get_disclosures(limit: int = Query(default=100, ge=1, le=500), symbol: str | None = None, risk_level: str | None = None) -> dict:
    return {"items": list_disclosure_events(limit=limit, symbol=symbol, risk_level=risk_level)}


@app.get("/api/disclosures/features")
def get_disclosure_features(symbols: str = Query(default="AAPL,MSFT,NVDA,SPY,QQQ,005930.KS,000660.KS,035420.KS"), lookback_days: int = Query(default=30, ge=1, le=365)) -> dict:
    symbol_list = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    return {"lookback_days": lookback_days, "features": disclosure_feature_summary(symbol_list, lookback_days)}


@app.get("/api/backtests/runs")
def get_backtest_runs(limit: int = Query(default=50, ge=1, le=500)) -> dict:
    return {"items": list_backtest_runs(limit)}


@app.post("/api/backtests/run")
def run_backtest_api(payload: BacktestRequest) -> dict:
    with get_connection() as conn:
        result = run_backtest(payload, conn)
        persist_backtest_result(conn, result, payload.model_dump())
        return result


@app.post("/api/backtests/sweep")
def run_backtest_sweep(payload: BacktestSweepRequest) -> dict:
    results = []
    with get_connection() as conn:
        for symbol in payload.symbols:
            for strategy in payload.strategies:
                if strategy == "ma_cross":
                    for short in payload.short_windows:
                        for long in payload.long_windows:
                            if short >= long:
                                continue
                            req = BacktestRequest(symbol=symbol, strategy=strategy, initial_cash=payload.initial_cash, fee_bps=payload.fee_bps, slippage_bps=payload.slippage_bps, short_window=short, long_window=long)
                            result = run_backtest(req, conn)
                            persist_backtest_result(conn, result, req.model_dump())
                            results.append({**result, "params": {"short_window": short, "long_window": long}})
                elif strategy == "rsi_reversion":
                    for buy in payload.rsi_buys:
                        for sell in payload.rsi_sells:
                            if buy >= sell:
                                continue
                            req = BacktestRequest(symbol=symbol, strategy=strategy, initial_cash=payload.initial_cash, fee_bps=payload.fee_bps, slippage_bps=payload.slippage_bps, rsi_buy=buy, rsi_sell=sell)
                            result = run_backtest(req, conn)
                            persist_backtest_result(conn, result, req.model_dump())
                            results.append({**result, "params": {"rsi_buy": buy, "rsi_sell": sell}})
    filtered = [r for r in results if r["trade_count"] >= payload.min_trades]
    ranked = sorted(filtered, key=lambda r: (r["total_return_pct"] - r["buy_hold_return_pct"], r["max_drawdown_pct"], r["trade_count"]), reverse=True)
    return {"count": len(results), "filtered_count": len(filtered), "items": ranked[: payload.limit]}


@app.post("/api/trades/buy", status_code=201)
def buy_trade(payload: TradeRequest) -> dict:
    return execute_trade("BUY", payload)


@app.post("/api/trades/sell", status_code=201)
def sell_trade(payload: TradeRequest) -> dict:
    return execute_trade("SELL", payload)


@app.get("/api/trades")
def list_trades() -> dict:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM paper_trades ORDER BY executed_at DESC, id DESC").fetchall()
        return {"items": [dict(row) for row in rows]}


@app.get("/api/paper-protective-orders")
def list_paper_protective_orders() -> dict:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM paper_protective_orders ORDER BY updated_at DESC, id DESC"
        ).fetchall()
        items = []
        for row in rows:
            item = dict(row)
            try:
                item["plan"] = json.loads(item.pop("plan_json") or "{}")
            except Exception:
                item["plan"] = {}
            items.append(item)
        return {"items": items}


@app.get("/api/portfolio")
def get_portfolio() -> dict:
    with get_connection() as conn:
        return compute_portfolio(conn)


@app.get("/api/portfolio/history")
def get_portfolio_history() -> dict:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM portfolio_snapshots ORDER BY snapshot_at ASC, id ASC"
        ).fetchall()
        return {"items": [dict(row) for row in rows]}


@app.post("/api/portfolio/reset")
def reset_portfolio() -> dict:
    with get_connection() as conn:
        conn.execute("DELETE FROM paper_trades")
        conn.execute("DELETE FROM positions")
        conn.execute("DELETE FROM portfolio_snapshots")
        create_portfolio_snapshot(conn)
        return {"reset": True, "cash": settings.initial_cash}


@app.get("/login")
def login_page() -> FileResponse:
    return no_cache_file_response(STATIC_DIR / "login.html")


@app.get("/users")
def users_page() -> FileResponse:
    return no_cache_file_response(STATIC_DIR / "users.html")


@app.get("/dashboard")
def dashboard() -> FileResponse:
    return no_cache_file_response(STATIC_DIR / "index.html")


@app.get("/monitor")
def monitor() -> FileResponse:
    return no_cache_file_response(STATIC_DIR / "monitor.html")


@app.get("/")
def index() -> FileResponse:
    return no_cache_file_response(STATIC_DIR / "monitor.html")


@app.get("/api/research/fund/committee-universe/latest")
def get_latest_committee_fund_universe() -> dict:
    return read_tmp_json("/tmp/committee_fund_universe_latest.json", {})
