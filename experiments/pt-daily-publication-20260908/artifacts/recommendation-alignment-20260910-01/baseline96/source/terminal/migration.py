"""Register immutable backups without duplicating any source rows."""
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from .domain import canonical, identity, instant, utcnow
from .archive import stamp, connect_archive, FIELDS


def register(source, read_db, *, kind, snapshot_at, expected_sha256=None):
    source, target = Path(source).resolve(), Path(read_db).resolve()
    if kind not in ("main", "evidence") or instant(snapshot_at) is None:
        raise ValueError("archive_metadata_invalid")
    if source == target:
        raise ValueError("source_target_must_differ")
    before = stamp(source)
    digest = hashlib.sha256()
    # One bounded streaming scan at registration, never on a page/GET.
    with source.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    sha = digest.hexdigest()
    if expected_sha256 and expected_sha256 != sha:
        raise ValueError("archive_digest_mismatch")
    with connect_archive(source) as db:
        tables = [table for table in FIELDS if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()]
    if stamp(source) != before:
        raise ValueError("archive_changed")
    archive_id = identity({"sha256": sha, "kind": kind, "snapshot_at": snapshot_at})
    receipt = {"id": archive_id, "kind": kind, "path": str(source), "sha256": sha,
               "snapshot_at": snapshot_at, "registered_at": utcnow(), "stamp": before,
               "tables": tables, "historical_only": True, "cross_database_atomic": False}
    with closing(sqlite3.connect(target)) as db, db:
        old = db.execute("SELECT payload FROM archives WHERE id=?", (archive_id,)).fetchone()
        if old:
            old = json.loads(old[0])
            if old["path"] != str(source) or old["stamp"] != before:
                raise ValueError("archive_identity_changed")
            return dict(old, reused=True)
        db.execute("INSERT INTO archives VALUES(?,?)", (archive_id, canonical(receipt)))
    return dict(receipt, reused=False)
