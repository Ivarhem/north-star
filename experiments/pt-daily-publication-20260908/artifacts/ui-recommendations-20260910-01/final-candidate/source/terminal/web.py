"""Read-only product API, plus a separate explicit login boundary."""
import os
import asyncio
import threading
from html import escape
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from . import query, archive
from .auth import Auth, pjtmgr_login

ASSETS = Path(__file__).parent / "assets"


def create_app(read_db=None, auth=None, root_path=None, secure_cookie=True):
    path = read_db or os.environ.get("PT_READ_DB", "state/terminal/read.sqlite3")
    if auth is None:
        provider = os.environ.get("PJTMGR_AUTH_BASE_URL") if os.environ.get("PAPER_TRADER_AUTH_PROVIDER") == "pjtmgr" else None
        auth = Auth(os.environ.get("PAPER_TRADER_SESSION_SECRET"), os.environ.get("PAPER_TRADER_AUTH_USERS"),
                    external_login=pjtmgr_login(provider) if provider else None)
    app = FastAPI(title="Paper Trader", root_path=root_path if root_path is not None else os.environ.get("APP_ROOT_PATH", ""), docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def authenticate(request: Request, call_next):
        route_path = request.scope["path"]
        prefix = request.scope.get("root_path", "").rstrip("/")
        if prefix and (route_path == prefix or route_path.startswith(prefix + "/")):
            route_path = route_path[len(prefix):] or "/"
        public = route_path in ("/", "/health", "/healthz", "/api/auth/login") or route_path.startswith("/assets/")
        user = auth.verify(request.cookies.get("pt_session", ""))
        if not public and user is None:
            return JSONResponse({"error": "authentication_required"}, status_code=401)
        request.state.user = user
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store" if route_path.startswith("/api/") else "no-cache"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'"
        return response

    @app.get("/health")
    @app.get("/healthz")
    def health():
        return {"process": "alive", "publication": "not_assessed"}

    @app.get("/")
    def index():
        base=escape((app.root_path.rstrip("/") or "")+"/",quote=True)
        return HTMLResponse((ASSETS/"index.html").read_text().replace("<head>",'<head><base href="'+base+'">',1))

    @app.post("/api/auth/login")
    async def login(request: Request):
        try:
            data = await request.json()
            user = auth.login(str(data.get("username", "")), str(data.get("password", "")))
        except (ValueError, AttributeError):
            user = None
        if not user:
            return JSONResponse({"error": "invalid_credentials"}, status_code=401)
        response = JSONResponse({"username": user["username"], "roles": user["roles"]})
        response.set_cookie("pt_session", auth.token(user), httponly=True, secure=secure_cookie, samesite="lax", path=app.root_path or "/", max_age=43200)
        return response

    @app.post("/api/auth/logout")
    def logout():
        response = JSONResponse({"logged_out": True})
        response.delete_cookie("pt_session", path=app.root_path or "/")
        return response

    @app.get("/api/auth/me")
    def me(request: Request):
        return {k: request.state.user[k] for k in ("username", "roles", "source")}

    @app.get("/api/overview")
    def overview():
        return query.overview(path)

    @app.get("/api/scopes/{name}")
    def scope(name: str):
        try:
            return query.scope(path, name)
        except KeyError:
            return JSONResponse({"error": "scope_not_found"}, status_code=404)

    @app.get("/api/evidence/{record_id}")
    def evidence(record_id: str):
        try:
            return query.evidence(path, record_id)
        except KeyError:
            return JSONResponse({"error": "evidence_not_found"}, status_code=404)

    @app.get("/api/performance")
    def performance():
        return {"items": query.documents(path, "performance"), **archive.catalog(path)}

    @app.get("/api/history/{archive_id}/{table}")
    async def history(request: Request, archive_id: str, table: str, cursor: str = None, limit: int = 50):
        cancelled = threading.Event()
        async def disconnect():
            while not cancelled.is_set():
                if await request.is_disconnected():
                    cancelled.set()
                    return
                await asyncio.sleep(0.05)
        watcher = asyncio.create_task(disconnect())
        try:
            return await run_in_threadpool(archive.page, path, archive_id, table, cursor=cursor, limit=limit, cancelled=cancelled.is_set)
        except ValueError as exc:
            return JSONResponse({"error": str(exc), "historical_only": True}, status_code=409)
        finally:
            cancelled.set()
            watcher.cancel()
            try:
                await watcher
            except asyncio.CancelledError:
                pass

    @app.get("/api/operations")
    def operations():
        return {"items": query.documents(path, "operations")}

    app.mount("/assets", StaticFiles(directory=ASSETS), name="assets")
    return app
