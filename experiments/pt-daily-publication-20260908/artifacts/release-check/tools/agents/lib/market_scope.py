from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ENABLED_MARKETS = ('KR',)


def market_of(symbol: str) -> str:
    return 'KR' if str(symbol or '').upper().endswith(('.KS', '.KQ')) else 'US'


def load_market_scope(path: str | Path | None = None) -> dict:
    path = Path(path) if path else ROOT / 'configs' / 'research_pipeline.yaml'
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        data = {}
    scope = data.get('market_scope') if isinstance(data, dict) else None
    if not isinstance(scope, dict):
        scope = {}
    enabled = [str(x).upper() for x in (scope.get('enabled_markets') or DEFAULT_ENABLED_MARKETS)]
    disabled = [str(x).upper() for x in (scope.get('disabled_markets') or [])]
    if not enabled:
        enabled = list(DEFAULT_ENABLED_MARKETS)
    return {
        'enabled_markets': enabled,
        'disabled_markets': disabled,
        'status_visibility_only_markets': [str(x).upper() for x in (scope.get('status_visibility_only_markets') or [])],
        'policy': scope.get('policy') or 'research_resource_scope',
        'reason': scope.get('reason') or '',
    }


def parse_markets(value: str | None, *, config_path: str | Path | None = None) -> list[str]:
    if value:
        markets = [x.strip().upper() for x in value.split(',') if x.strip()]
        return markets or list(DEFAULT_ENABLED_MARKETS)
    return list(load_market_scope(config_path).get('enabled_markets') or DEFAULT_ENABLED_MARKETS)


def market_allowed(symbol: str, markets: list[str] | tuple[str, ...] | set[str] | None = None) -> bool:
    allowed = {str(x).upper() for x in (markets or DEFAULT_ENABLED_MARKETS)}
    return market_of(symbol) in allowed


def filter_symbols(symbols: list[str], markets: list[str] | tuple[str, ...] | set[str] | None = None) -> list[str]:
    out: list[str] = []
    for symbol in symbols:
        sym = str(symbol or '').upper().strip()
        if sym and market_allowed(sym, markets) and sym not in out:
            out.append(sym)
    return out


def logic_allowed(logic: str, markets: list[str] | tuple[str, ...] | set[str] | None = None) -> bool:
    allowed = {str(x).upper() for x in (markets or DEFAULT_ENABLED_MARKETS)}
    logic = str(logic or '')
    if 'US' not in allowed and logic.startswith('us_'):
        return False
    return True


def filter_logics(logics: list[str], markets: list[str] | tuple[str, ...] | set[str] | None = None) -> list[str]:
    out: list[str] = []
    for logic in logics:
        value = str(logic or '').strip()
        if value and logic_allowed(value, markets) and value not in out:
            out.append(value)
    return out


def scope_summary(markets: list[str] | tuple[str, ...] | set[str] | None = None) -> dict:
    scope = load_market_scope()
    enabled = [str(x).upper() for x in (markets or scope.get('enabled_markets') or DEFAULT_ENABLED_MARKETS)]
    return {
        'enabled_markets': enabled,
        'disabled_markets': scope.get('disabled_markets') or [],
        'status_visibility_only_markets': scope.get('status_visibility_only_markets') or [],
        'policy': scope.get('policy'),
        'reason': scope.get('reason'),
    }
