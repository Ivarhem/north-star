#!/usr/bin/env python3
"""Market-aware round-trip transaction cost model for net-of-cost metrics.

Gross metrics elsewhere stay untouched; this module only supplies the cost
side so callers can persist parallel net_* fields. Defaults are conservative
Korean retail assumptions; override via configs/cost_model.json.
kr_sell_tax_bps is the sell-side securities transaction tax (incl. special
rural tax) applied to .KS/.KQ listings only — verify the current-year rate
when calibrating.
"""
from __future__ import annotations

import json
import os

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CONFIG_PATH = os.path.join(_ROOT, "configs", "cost_model.json")

DEFAULTS = {
    "buy_fee_bps": 3.0,
    "sell_fee_bps": 3.0,
    "slippage_bps_per_side": 5.0,
    "kr_sell_tax_bps": 15.0,
}

_cfg_cache: dict | None = None


def config() -> dict:
    global _cfg_cache
    if _cfg_cache is None:
        cfg = dict(DEFAULTS)
        try:
            with open(CONFIG_PATH) as f:
                loaded = json.load(f)
            cfg.update({k: float(v) for k, v in loaded.items() if k in DEFAULTS})
        except Exception:
            pass
        _cfg_cache = cfg
    return _cfg_cache


def is_kr_listing(symbol: str | None) -> bool:
    return bool(symbol) and symbol.upper().endswith((".KS", ".KQ"))


def round_trip_cost_bps(symbol: str | None) -> float:
    c = config()
    bps = c["buy_fee_bps"] + c["sell_fee_bps"] + 2 * c["slippage_bps_per_side"]
    if is_kr_listing(symbol):
        bps += c["kr_sell_tax_bps"]
    return round(bps, 2)


def net_return_pct(gross_return_pct: float | None, symbol: str | None) -> float | None:
    if gross_return_pct is None:
        return None
    return round(float(gross_return_pct) - round_trip_cost_bps(symbol) / 100.0, 2)
