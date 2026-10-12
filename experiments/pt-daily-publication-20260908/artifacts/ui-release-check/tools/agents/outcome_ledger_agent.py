#!/usr/bin/env python3
"""Clean measurement layer: deduplicated fixed-horizon outcome ledger.

Why this exists (2026-07-21 review): the legacy outcome tables mix three
biases — newest-first LIMIT recompute freezes ~76% of rows as pending,
complete/stopped_out split flips the sign of any slice, and hourly
re-recommendations weight the same bet up to ~50x. This agent rebuilds
performance measurement from raw inputs with one convention set:

  * unit of account  : one (symbol, KST trade date) — first rec of the day
  * entry            : official close of first price bar >= trade_date
  * horizons         : fixed 1 / 5 / 20 trading bars, no stop simulation
                       (stops are strategy; this layer only measures)
  * benchmark        : .KQ -> ^KQ11, other KR -> ^KS11, US -> SPY, same
                       date pair as the symbol's entry/exit
  * net-of-cost      : gross minus tools/agents/cost_model.py round trip
  * restatement-safe : rows recomputed for a rolling window (bars are
                       rewritten nightly up to ~1 month back)
  * finality         : a row is inserted only when the exit bar exists;
                       "pending" = absent, never frozen

Writes table `outcome_ledger` (INSERT OR REPLACE, UNIQUE(trade_date,
symbol, horizon_bars)). Legacy tables are left untouched.

Usage:
  outcome_ledger_agent.py --backfill --report     # full history rebuild
  outcome_ledger_agent.py --days 40 --report      # daily incremental (cron)
  outcome_ledger_agent.py --dry-run               # compute, no writes
"""
from __future__ import annotations

import argparse
import bisect
import json
import math
import os
import sqlite3
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cost_model import round_trip_cost_bps  # noqa: E402

DB_PATH = os.path.join(ROOT, "paper_trader.db")
STATE_DIR = os.path.join(ROOT, "state", "outcome_ledger")
HORIZONS = (1, 5, 20)
# heuristic data-quality guards (splits/unit glitches, see review notes)
KR_H1_LIMIT_PCT = 31.0          # KR daily price limit is +/-30%
WINDOW_JUMP_PCT = {"KR": 45.0, "US": 80.0}

SCHEMA = """
CREATE TABLE IF NOT EXISTS outcome_ledger (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trade_date TEXT NOT NULL,
    market TEXT NOT NULL,
    symbol TEXT NOT NULL,
    horizon_bars INTEGER NOT NULL,
    first_history_id INTEGER,
    first_run_at TEXT,
    n_recs INTEGER,
    action TEXT,
    score REAL,
    strategy_id TEXT,
    entry_date TEXT NOT NULL,
    entry_close REAL NOT NULL,
    entry_gap_days INTEGER,
    exit_date TEXT NOT NULL,
    exit_close REAL NOT NULL,
    fwd_pct REAL NOT NULL,
    bmk_symbol TEXT,
    bmk_pct REAL,
    exc_pct REAL,
    cost_bps REAL,
    net_fwd_pct REAL,
    net_exc_pct REAL,
    ca_flag INTEGER NOT NULL DEFAULT 0,
    suspect_flag TEXT,
    computed_at TEXT NOT NULL,
    UNIQUE(trade_date, symbol, horizon_bars)
);
"""
INDEX_SQL = (
    "CREATE INDEX IF NOT EXISTS idx_outcome_ledger_date "
    "ON outcome_ledger(trade_date, market, horizon_bars)"
)


def log(msg: str) -> None:
    print(f"[outcome_ledger] {datetime.now(timezone.utc).isoformat(timespec='seconds')} {msg}", flush=True)


def benchmark_for(symbol: str, market: str) -> str:
    if market == "US":
        return "SPY"
    if symbol.upper().endswith(".KQ"):
        return "^KQ11"
    return "^KS11"


# ---------- tiny stats helpers (stdlib only) ----------

def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def median(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def _ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def pearson(xs, ys):
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    sxx = sum((a - mx) ** 2 for a in xs)
    syy = sum((b - my) ** 2 for b in ys)
    if sxx <= 0 or syy <= 0:
        return None
    return sxy / math.sqrt(sxx * syy)


def spearman(xs, ys):
    return pearson(_ranks(xs), _ranks(ys))


def ols(xs, ys):
    """simple regression y = a + b*x with t-stats."""
    pairs = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
    n = len(pairs)
    if n < 8:
        return {"n": n}
    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 0:
        return {"n": n}
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    a = my - b * mx
    ssr = sum((y - (a + b * x)) ** 2 for x, y in zip(xs, ys))
    sst = sum((y - my) ** 2 for y in ys)
    s2 = ssr / (n - 2)
    se_b = math.sqrt(s2 / sxx)
    se_a = math.sqrt(s2 * (1 / n + mx * mx / sxx))
    return {
        "n": n,
        "alpha": round(a, 4),
        "beta": round(b, 3),
        "r2": round(1 - ssr / sst, 3) if sst > 0 else None,
        "t_alpha": round(a / se_a, 2) if se_a > 0 else None,
        "t_beta": round(b / se_b, 2) if se_b > 0 else None,
    }


def cum_pct(daily_pcts):
    acc = 1.0
    for r in daily_pcts:
        acc *= 1 + r / 100.0
    return (acc - 1) * 100.0


# ---------- data loading ----------

def load_dedup_recs(con, since: str | None):
    sql = """
        WITH ranked AS (
            SELECT id, symbol, market, action, score, strategy_id, run_at,
                   date(run_at, '+9 hours') AS trade_date,
                   ROW_NUMBER() OVER (
                       PARTITION BY symbol, date(run_at, '+9 hours')
                       ORDER BY run_at, id) AS rn,
                   COUNT(*) OVER (
                       PARTITION BY symbol, date(run_at, '+9 hours')) AS n_recs
            FROM recommendation_history
        )
        SELECT trade_date, market, symbol, id, run_at, action, score,
               strategy_id, n_recs
        FROM ranked WHERE rn = 1
    """
    params: list = []
    if since:
        sql += " AND trade_date >= ?"
        params.append(since)
    rows = con.execute(sql, params).fetchall()
    return [r for r in rows if r[2] and not r[2].startswith("^")]


def load_bars(con, symbols, start_date):
    bars = {}
    symbols = list(symbols)
    for i in range(0, len(symbols), 400):
        chunk = symbols[i:i + 400]
        q = ",".join("?" for _ in chunk)
        for sym, d, c in con.execute(
            f"SELECT symbol, date, close FROM price_bars "
            f"WHERE timeframe='1d' AND date >= ? AND symbol IN ({q}) "
            f"ORDER BY symbol, date",
            [start_date, *chunk],
        ):
            if c:
                bars.setdefault(sym, ([], []))
                bars[sym][0].append(d)
                bars[sym][1].append(float(c))
    return bars


def load_ca_flags(con):
    flags = {}
    try:
        for sym, ev in con.execute(
            "SELECT symbol, COALESCE(event_date,'') FROM corporate_action_flags WHERE active=1"
        ):
            flags.setdefault(sym, []).append(ev)
    except sqlite3.OperationalError:
        pass
    return flags


# ---------- core computation ----------

def compute_rows(recs, bars, ca_flags):
    computed, skipped_no_bars, awaiting = [], 0, {h: 0 for h in HORIZONS}
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for trade_date, market, symbol, hid, run_at, action, score, strat, n_recs in recs:
        series = bars.get(symbol)
        if not series:
            skipped_no_bars += 1
            continue
        dates, closes = series
        pos = bisect.bisect_left(dates, trade_date)
        if pos >= len(dates):
            skipped_no_bars += 1
            continue
        entry_date, entry_close = dates[pos], closes[pos]
        if entry_close <= 0:
            skipped_no_bars += 1
            continue
        gap = (datetime.strptime(entry_date, "%Y-%m-%d")
               - datetime.strptime(trade_date, "%Y-%m-%d")).days
        bsym = benchmark_for(symbol, market)
        bseries = bars.get(bsym)
        cost = round_trip_cost_bps(symbol)
        for h in HORIZONS:
            j = pos + h
            if j >= len(dates):
                awaiting[h] += 1
                continue
            exit_date, exit_close = dates[j], closes[j]
            fwd = (exit_close / entry_close - 1) * 100
            bmk = exc = None
            if bseries:
                bi = bisect.bisect_right(bseries[0], entry_date) - 1
                bj = bisect.bisect_right(bseries[0], exit_date) - 1
                if bi >= 0 and bj >= 0 and bseries[1][bi] > 0:
                    bmk = (bseries[1][bj] / bseries[1][bi] - 1) * 100
                    exc = fwd - bmk
            suspect = None
            if market == "KR" and h == 1 and abs(fwd) > KR_H1_LIMIT_PCT:
                suspect = "limit_break"
            else:
                jump = WINDOW_JUMP_PCT.get(market, 80.0)
                for k in range(pos + 1, j + 1):
                    prev = closes[k - 1]
                    if prev > 0 and abs(closes[k] / prev - 1) * 100 > jump:
                        suspect = "window_jump"
                        break
            ca = 1 if symbol in ca_flags else 0
            computed.append((
                trade_date, market, symbol, h, hid, run_at, n_recs, action,
                score, strat, entry_date, entry_close, gap, exit_date,
                exit_close, round(fwd, 4), bsym,
                round(bmk, 4) if bmk is not None else None,
                round(exc, 4) if exc is not None else None,
                cost,
                round(fwd - cost / 100.0, 4),
                round(exc - cost / 100.0, 4) if exc is not None else None,
                ca, suspect, now,
            ))
    return computed, skipped_no_bars, awaiting


def upsert(con, rows):
    con.execute("PRAGMA busy_timeout=45000")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute(SCHEMA)
    con.execute(INDEX_SQL)
    con.executemany(
        """INSERT OR REPLACE INTO outcome_ledger (
            trade_date, market, symbol, horizon_bars, first_history_id,
            first_run_at, n_recs, action, score, strategy_id, entry_date,
            entry_close, entry_gap_days, exit_date, exit_close, fwd_pct,
            bmk_symbol, bmk_pct, exc_pct, cost_bps, net_fwd_pct, net_exc_pct,
            ca_flag, suspect_flag, computed_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        rows,
    )
    con.commit()


# ---------- reporting ----------

def week_key(date_str: str) -> str:
    return datetime.strptime(date_str, "%Y-%m-%d").strftime("%G-%V")


def build_report(con):
    rows = con.execute(
        """SELECT trade_date, market, symbol, horizon_bars, action, score,
                  fwd_pct, bmk_pct, exc_pct, net_exc_pct, suspect_flag
           FROM outcome_ledger"""
    ).fetchall()
    clean = [r for r in rows if r[10] is None]
    suspects = len(rows) - len(clean)
    rep = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "rows_total": len(rows),
        "rows_suspect_excluded": suspects,
        "markets": {},
        "weekly": {},
        "ic": {},
        "actions": {},
        "notes": [
            "unit = (symbol, KST date), first rec of day; entry = official close",
            "fixed horizons, no stop simulation; net = gross - cost_model round trip",
            "suspect rows (splits/unit jumps) excluded from all aggregates below",
        ],
    }
    lines = ["", "=== outcome_ledger report ==="]
    lines.append(f"rows={len(rows)} (suspect excluded from stats: {suspects})")

    for mkt in ("KR", "US"):
        rep["markets"][mkt] = {}
        for h in HORIZONS:
            sub = [r for r in clean if r[1] == mkt and r[3] == h]
            if not sub:
                continue
            exc = [r[8] for r in sub if r[8] is not None]
            net = [r[9] for r in sub if r[9] is not None]
            blk = {
                "n": len(sub),
                "fwd_mean": round(mean([r[6] for r in sub]), 3),
                "exc_mean": round(mean(exc), 3) if exc else None,
                "net_exc_mean": round(mean(net), 3) if net else None,
                "net_exc_median": round(median(net), 3) if net else None,
                "exc_win_rate": round(sum(1 for e in exc if e > 0) / len(exc), 3) if exc else None,
            }
            rep["markets"][mkt][f"h{h}"] = blk
            lines.append(
                f"{mkt} h={h:>2}: n={blk['n']:>5} fwd={blk['fwd_mean']:>7} "
                f"exc={blk['exc_mean']:>7} net_exc={blk['net_exc_mean']:>7} "
                f"win(exc>0)={blk['exc_win_rate']}"
            )

    # daily cohort (h=1) per market: OLS vs benchmark + cumulative
    for mkt in ("KR", "US"):
        sub = [r for r in clean if r[1] == mkt and r[3] == 1 and r[7] is not None]
        by_day = {}
        for r in sub:
            by_day.setdefault(r[0], ([], []))
            by_day[r[0]][0].append(r[6])
            by_day[r[0]][1].append(r[7])
        days = sorted(by_day)
        fwd_d = [mean(by_day[d][0]) for d in days]
        bmk_d = [mean(by_day[d][1]) for d in days]
        if len(days) >= 8:
            reg = ols(bmk_d, fwd_d)
            cum_f, cum_b = round(cum_pct(fwd_d), 2), round(cum_pct(bmk_d), 2)
            rep["markets"].setdefault(mkt, {})["cohort_h1"] = {
                **reg, "cum_cohort_pct": cum_f, "cum_bmk_pct": cum_b,
                "days": len(days),
            }
            lines.append(
                f"{mkt} cohort(h1): days={len(days)} alpha={reg.get('alpha')}%/d "
                f"(t={reg.get('t_alpha')}) beta={reg.get('beta')} "
                f"cum={cum_f}% vs bmk={cum_b}%"
            )

    # weekly table (h=1 and h=20, KR)
    for h in (1, 20):
        wk = {}
        for r in clean:
            if r[1] != "KR" or r[3] != h:
                continue
            k = week_key(r[0])
            wk.setdefault(k, ([], [], []))
            wk[k][0].append(r[6])
            if r[8] is not None:
                wk[k][1].append(r[8])
            if r[9] is not None:
                wk[k][2].append(r[9])
        tbl = {
            k: {
                "n": len(v[0]),
                "fwd": round(mean(v[0]), 3),
                "exc": round(mean(v[1]), 3) if v[1] else None,
                "net_exc": round(mean(v[2]), 3) if v[2] else None,
            }
            for k, v in sorted(wk.items())
        }
        rep["weekly"][f"KR_h{h}"] = tbl
        lines.append(f"KR weekly h={h}: " + " | ".join(
            f"{k} n={v['n']} net_exc={v['net_exc']}" for k, v in tbl.items()))

    # daily rank IC of score vs excess
    for h in (1, 5, 20):
        by_day = {}
        for r in clean:
            if r[3] != h or r[5] is None or r[8] is None:
                continue
            by_day.setdefault(r[0], ([], []))
            by_day[r[0]][0].append(r[5])
            by_day[r[0]][1].append(r[8])
        ics = []
        for d, (s, e) in by_day.items():
            if len(s) >= 15:
                ic = spearman(s, e)
                if ic is not None:
                    ics.append(ic)
        if len(ics) >= 5:
            m = mean(ics)
            sd = math.sqrt(sum((x - m) ** 2 for x in ics) / (len(ics) - 1))
            t = m / (sd / math.sqrt(len(ics))) if sd > 0 else None
            rep["ic"][f"h{h}"] = {"mean": round(m, 4), "n_days": len(ics),
                                  "t": round(t, 2) if t else None}
            lines.append(f"IC(score->exc) h={h}: mean={m:.4f} n_days={len(ics)} t={t:.2f}")

    # action split (h=5)
    for act in ("candidate_buy_zone", "watch", "avoid"):
        sub = [r for r in clean if r[3] == 5 and r[4] == act]
        if sub:
            rep["actions"][act] = {
                "n": len(sub),
                "fwd5": round(mean([r[6] for r in sub]), 3),
                "net_exc5": round(mean([r[9] for r in sub if r[9] is not None]), 3),
            }
    lines.append("actions(h5): " + json.dumps(rep["actions"], ensure_ascii=False))
    return rep, "\n".join(lines)


def write_state(rep: dict) -> None:
    os.makedirs(STATE_DIR, exist_ok=True)
    path = os.path.join(STATE_DIR, "summary.json")
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", default=DB_PATH)
    ap.add_argument("--backfill", action="store_true", help="process full history")
    ap.add_argument("--days", type=int, default=40,
                    help="rolling recompute window in calendar days (ignored with --backfill)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()

    since = None
    if not args.backfill:
        since = (datetime.now(timezone.utc) + timedelta(hours=9)
                 - timedelta(days=args.days)).strftime("%Y-%m-%d")

    ro = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    recs = load_dedup_recs(ro, since)
    log(f"dedup symbol-days to consider: {len(recs)} (since={since or 'ALL'})")
    if not recs:
        return 0
    symbols = {r[2] for r in recs} | {"^KS11", "^KQ11", "SPY"}
    min_date = min(r[0] for r in recs)
    bars = load_bars(ro, symbols, min_date)
    log(f"bars loaded: symbols={len(bars)} (needed {len(symbols)})")
    ca_flags = load_ca_flags(ro)
    rows, no_bars, awaiting = compute_rows(recs, bars, ca_flags)
    ro.close()
    log(f"computed rows={len(rows)} skipped_no_bars={no_bars} "
        f"awaiting_exit_bar={awaiting}")
    suspects = sum(1 for r in rows if r[23] is not None)
    log(f"suspect-flagged rows: {suspects}")

    if args.dry_run:
        log("dry-run: no writes")
        return 0

    rw = sqlite3.connect(args.db, timeout=45)
    upsert(rw, rows)
    log("upsert committed")
    if args.report:
        rep, text = build_report(rw)
        rep["coverage"] = {
            "dedup_considered": len(recs),
            "skipped_no_bars": no_bars,
            "awaiting_exit_bar": {f"h{h}": n for h, n in awaiting.items()},
        }
        write_state(rep)
        print(text, flush=True)
        log(f"summary written to {os.path.join(STATE_DIR, 'summary.json')}")
    rw.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
