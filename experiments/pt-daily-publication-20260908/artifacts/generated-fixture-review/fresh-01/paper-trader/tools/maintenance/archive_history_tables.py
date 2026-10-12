#!/usr/bin/env python3
"""Nightly archiver for paper_trader hot-DB history tables.

Design (2026-07-06): the hot DB reached 22.8GB in ~3 months, dominated by JSON
blob history tables (validation results 6GB, recommendation history 5.9GB, org
reports 4.3GB, runs 2.2GB) — not price bars (0.5GB). This moves rows older than
each table's keep window into archive/paper_trader_archive.db in capped batches.

Safety: rows are copied with INSERT OR IGNORE (dedup on original PK), the delete
runs in the same transaction, and counts are asserted. A crash can at worst leave
a batch copied-but-not-deleted; the next run's OR IGNORE makes that harmless.
The hot file does not shrink (freed pages are reused) — growth stops instead.
Historical research can ATTACH the archive DB read-only when it needs old rows.
"""
import argparse
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOT = os.path.join(ROOT, "paper_trader.db")
ARCHIVE = os.path.join(ROOT, "archive", "paper_trader_archive.db")

# table -> (date_column, keep_days)
POLICY = {
    "agent_runs": ("created_at", 90),
    "research_org_reports": ("created_at", 120),
    "recommendation_runs": ("created_at", 180),
    "recommendation_history": ("created_at", 400),
    "recommendation_validation_results": ("created_at", 400),
    "price_bars": ("date", 1500),
}


def ensure_archive_table(conn, table):
    row = conn.execute(
        "SELECT sql FROM main.sqlite_master WHERE type='table' AND name=?", (table,)
    ).fetchone()
    if not row or not row[0]:
        return False
    ddl = row[0]
    marker = "CREATE TABLE %s" % table
    if marker not in ddl:
        print("skip %s: unexpected DDL shape" % table)
        return False
    ddl = ddl.replace(marker, "CREATE TABLE IF NOT EXISTS archive.%s" % table, 1)
    conn.execute(ddl)
    return True


def archive_table(conn, table, col, keep_days, batch_rows, max_batches, dry_run):
    cutoff = "-%d days" % keep_days
    if dry_run:
        n = conn.execute(
            "SELECT count(*) FROM main.%s WHERE %s < date('now', ?)" % (table, col),
            (cutoff,),
        ).fetchone()[0]
        print("[dry-run] %s: %d rows older than %d days" % (table, n, keep_days))
        return 0, 0

    if not ensure_archive_table(conn, table):
        return 0, 0

    moved_total = 0
    batches = 0
    while batches < max_batches:
        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.execute(
                "CREATE TEMP TABLE batch_ids AS SELECT rowid AS rid FROM main.%s "
                "WHERE %s < date('now', ?) LIMIT ?" % (table, col),
                (cutoff, batch_rows),
            )
            n = conn.execute("SELECT count(*) FROM batch_ids").fetchone()[0]
            if n == 0:
                conn.execute("DROP TABLE batch_ids")
                conn.commit()
                break
            conn.execute(
                "INSERT OR IGNORE INTO archive.%s SELECT * FROM main.%s "
                "WHERE rowid IN (SELECT rid FROM batch_ids)" % (table, table)
            )
            conn.execute(
                "DELETE FROM main.%s WHERE rowid IN (SELECT rid FROM batch_ids)" % table
            )
            deleted = conn.execute("SELECT changes()").fetchone()[0]
            if deleted != n:
                raise RuntimeError(
                    "%s: batch delete count %d != selected %d" % (table, deleted, n)
                )
            conn.execute("DROP TABLE batch_ids")
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        moved_total += n
        batches += 1
    return moved_total, batches


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch-rows", type=int, default=50000)
    ap.add_argument("--max-batches", type=int, default=40, help="total across tables")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    os.makedirs(os.path.dirname(ARCHIVE), exist_ok=True)
    conn = sqlite3.connect(HOT, timeout=90)
    conn.execute("PRAGMA busy_timeout=90000")
    conn.execute("ATTACH DATABASE ? AS archive", (ARCHIVE,))
    conn.execute("PRAGMA archive.journal_mode=WAL")

    budget = args.max_batches
    summary = []
    for table, (col, keep) in POLICY.items():
        if budget <= 0:
            break
        moved, used = archive_table(
            conn, table, col, keep, args.batch_rows, budget, args.dry_run
        )
        budget -= used
        if moved:
            summary.append("%s: moved %d" % (table, moved))

    if not args.dry_run:
        hot_pages = conn.execute("PRAGMA main.page_count").fetchone()[0]
        arc_pages = conn.execute("PRAGMA archive.page_count").fetchone()[0]
        print(
            "done: %s | hot %.1fGB archive %.2fGB"
            % (
                "; ".join(summary) or "nothing to move",
                hot_pages * 4096 / 1e9,
                arc_pages * 4096 / 1e9,
            )
        )
    conn.close()


if __name__ == "__main__":
    main()
