"""Lossless, idempotent archive migration. Source stays read-only and untouched.

Historical rows are not synthesized into current publication. Account-like fields
remain opaque: no printing, interpretation, or conversion to a new success.
"""
import base64
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from .domain import canonical, identity, utcnow


def encode(value):
    if isinstance(value, bytes):
        return {"type": "blob", "value": base64.b64encode(value).decode()}
    return {"type": "null" if value is None else "integer" if isinstance(value,int) else "real" if isinstance(value,float) else "text", "value": value}


def decode(value):
    return base64.b64decode(value["value"]) if value["type"]=="blob" else value["value"]


def migrate(source, target):
    source, target = Path(source).resolve(), Path(target).resolve()
    if source == target:
        raise ValueError("source_target_must_differ")
    source_key=identity(str(source))
    # Read a single consistent snapshot, including WAL, with no source pragmas that write.
    with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)) as src, closing(sqlite3.connect(target)) as dst, dst:
        src.execute("PRAGMA query_only=ON");src.execute("BEGIN")
        dst.execute("BEGIN IMMEDIATE")
        existing=dst.execute("SELECT payload FROM migrations WHERE id=?",(source_key,)).fetchone()
        schemas=src.execute("SELECT type,name,tbl_name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name").fetchall()
        counts={};hashes={}
        for kind,name,table,sql in schemas:
            if kind!="table":continue
            quoted='"'+name.replace('"','""')+'"'
            rows=src.execute("SELECT * FROM "+quoted)
            columns=[col[0] for col in rows.description]
            digest=[];count=0
            for number,row in enumerate(rows):
                payload=canonical({"columns":columns,"values":[encode(v) for v in row]})
                digest.append(identity(json.loads(payload)));count+=1
                if not existing:dst.execute("INSERT INTO migration_rows VALUES(?,?,?,?)",(source_key,name,number,payload))
            counts[name]=count;hashes[name]=identity(digest)
        manifest={"source_id":source_key,"schemas":schemas,"table_counts":counts,"table_hashes":hashes,
                  "historical_only":True,"source_modified":False}
        content_hash=identity(manifest)
        if existing:
            old=json.loads(existing[0])
            if old["content_hash"]!=content_hash:raise ValueError("source_changed_since_migration_use_new_snapshot")
            return dict(old,reused=True)
        receipt=dict(manifest,content_hash=content_hash,migrated_at=utcnow(),reused=False)
        dst.execute("INSERT INTO migrations VALUES(?,?)",(source_key,canonical(receipt)))
        return receipt


def archived_rows(target, source_id, table):
    with closing(sqlite3.connect(Path(target).resolve().as_uri()+"?mode=ro",uri=True)) as db:
        for (payload,) in db.execute("SELECT payload FROM migration_rows WHERE source=? AND table_name=? ORDER BY row_number",(source_id,table)):
            row=json.loads(payload)
            yield dict(zip(row["columns"],[decode(v) for v in row["values"]]))


def history_projection(target,receipt):
    """Only explicit product fields enter the authenticated read DB; opaque rows stay archived."""
    fields={"paper_trades":["id","symbol","side","quantity","price","fees","executed_at"],
            "positions":["symbol","quantity","average_cost","updated_at"],
            "portfolio_snapshots":["id","snapshot_at","cash","positions_value","total_value","unrealized_pnl","realized_pnl"],
            "recommendation_history":["id","run_at","symbol","market","action","score","strategy_id"]}
    result=[]
    for table,columns in fields.items():
        if table not in receipt["table_counts"]:continue
        rows=[{key:row.get(key) for key in columns} for row in archived_rows(target,receipt["source_id"],table)]
        result.append({"id":receipt["source_id"]+":"+table,"table":table,"columns":columns,"rows":rows,
                       "historical_only":True,"migrated_at":receipt["migrated_at"],"source_id":receipt["source_id"]})
    return result
