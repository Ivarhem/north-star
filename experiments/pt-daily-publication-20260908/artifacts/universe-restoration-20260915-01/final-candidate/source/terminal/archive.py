"""Bounded read-only history from registered immutable backup files."""
import base64
import json
import sqlite3
import stat
import time
import math
from contextlib import contextmanager
from pathlib import Path
from .domain import canonical

MAX_ROWS = 100
MAX_TEXT = 512
FIELDS = {
    "paper_trades": ["id", "symbol", "side", "quantity", "price", "fees", "executed_at"],
    "positions": ["symbol", "quantity", "average_cost", "updated_at"],
    "portfolio_snapshots": ["id", "snapshot_at", "cash", "positions_value", "total_value", "unrealized_pnl", "realized_pnl"],
    "recommendation_history": ["id", "run_at", "symbol", "market", "action", "score", "strategy_id"],
}


def stamp(path):
    path = Path(path)
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o222:
        raise ValueError("archive_requires_readonly_regular_backup")
    if any(Path(str(path) + suffix).exists() for suffix in ("-wal", "-journal")):
        raise ValueError("archive_has_live_journal")
    return {"device": info.st_dev, "inode": info.st_ino, "bytes": info.st_size,
            "mtime_ns": info.st_mtime_ns, "ctime_ns": info.st_ctime_ns}


@contextmanager
def connect_archive(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        db.execute("PRAGMA query_only=ON")
        yield db
    finally:
        db.close()


@contextmanager
def registry(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        db.execute("PRAGMA query_only=ON")
        yield db
    finally:
        db.close()


def registered(read_db, archive_id):
    with registry(read_db) as db:
        row = db.execute("SELECT payload FROM archives WHERE id=?", (archive_id,)).fetchone()
        if not row:
            raise ValueError("archive_not_registered")
        return json.loads(row[0])


def catalog(read_db):
    with registry(read_db) as db:
        rows = [json.loads(row[0]) for row in db.execute("SELECT payload FROM archives ORDER BY id LIMIT 101")]
    return {"archives": [{k: r[k] for k in ("id", "kind", "snapshot_at", "tables", "historical_only", "cross_database_atomic")} for r in rows[:100]],
            "inventory_truncated": len(rows) > 100}


def page(read_db, archive_id, table, *, cursor=None, limit=50, cancelled=lambda: False, timeout=1.0):
    if table not in FIELDS or type(limit) is not int or not 1 <= limit <= MAX_ROWS:
        raise ValueError("archive_page_invalid")
    receipt = registered(read_db, archive_id)
    if table not in receipt["tables"]:
        raise ValueError("archive_table_unavailable")
    path = Path(receipt["path"])
    if stamp(path) != receipt["stamp"]:
        raise ValueError("archive_identity_changed")
    key = {"archive": archive_id, "table": table, "sha256": receipt["sha256"]}
    after = None
    if cursor:
        try:
            if len(cursor) > 8192:
                raise ValueError()
            decoded = json.loads(base64.urlsafe_b64decode(cursor))
            after = decoded.pop("after")
            if decoded != key or not isinstance(after, list) or len(after) > 8:
                raise ValueError()
            if any(type(v) not in (str, int, float) or len(str(v)) > MAX_TEXT or (type(v) is float and not math.isfinite(v)) for v in after):
                raise ValueError()
        except Exception as exc:
            raise ValueError("archive_cursor_invalid") from exc
    deadline = time.monotonic() + min(max(timeout, 0), 2.0)
    def stop():
        return cancelled() or time.monotonic() >= deadline
    if stop():
        raise ValueError("archive_read_cancelled_retry_same_cursor")
    q = lambda value: '"' + value.replace('"', '""') + '"'
    try:
        with connect_archive(path) as db:
            db.set_progress_handler(stop, 100)
            schema = db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()[0]
            columns = {row[1]: row for row in db.execute("PRAGMA table_info(" + q(table) + ")")}
            keys = ["_rowid_"] if "WITHOUT ROWID" not in schema.upper() else [r[1] for r in sorted(columns.values(), key=lambda r: r[5]) if r[5]]
            if "_rowid_" in columns or not keys or len(keys) > 8:
                raise ValueError("archive_order_unsupported")
            if after is not None and len(after) != len(keys):
                raise ValueError("archive_cursor_invalid")
            public = FIELDS[table]
            # Truncate before values cross into Python; opaque/blob fields never leave SQLite.
            expr = lambda c: ("CASE WHEN typeof("+q(c)+") IN ('integer','real','null') THEN "+q(c)+
                              " WHEN typeof("+q(c)+")='text' THEN substr("+q(c)+",1,512) ELSE NULL END")
            projections = [expr(c) if c in columns else "NULL" for c in public]
            key_expr = ["CASE WHEN length(CAST("+q(k)+" AS TEXT))<=512 THEN "+q(k)+" ELSE NULL END" for k in keys]
            ordering = ",".join(q(k) for k in keys)
            where = " WHERE ("+ordering+") > ("+",".join("?" for _ in keys)+")" if after is not None else ""
            sql = "SELECT "+",".join(key_expr+projections)+" FROM "+q(table)+where+" ORDER BY "+ordering+" LIMIT ?"
            rows, last, more = [], None, False
            for values in db.execute(sql, (*after, limit+1) if after is not None else (limit+1,)):
                if stop():
                    raise ValueError("archive_read_cancelled_retry_same_cursor")
                if any(v is None or type(v) not in (str,int,float) for v in values[:len(keys)]):
                    raise ValueError("archive_order_key_unsupported")
                if len(rows) == limit:
                    more = True
                    break
                last = list(values[:len(keys)])
                rows.append(dict(zip(public, [None if type(v) is float and not math.isfinite(v) else v for v in values[len(keys):]])))
    except sqlite3.OperationalError as exc:
        if stop():
            raise ValueError("archive_read_cancelled_retry_same_cursor") from exc
        raise ValueError("archive_read_unavailable") from exc
    if stamp(path) != receipt["stamp"]:
        raise ValueError("archive_identity_changed")
    next_cursor = base64.urlsafe_b64encode(canonical(dict(key, after=last)).encode()).decode() if more else None
    return {"archive_id": archive_id, "kind": receipt["kind"], "table": table, "columns": public, "rows": rows,
            "next_cursor": next_cursor, "historical_only": True, "snapshot_at": receipt["snapshot_at"],
            "text_limit": MAX_TEXT, "order": keys, "limit": limit}
