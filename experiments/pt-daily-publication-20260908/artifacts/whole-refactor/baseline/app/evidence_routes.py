"""Evidence routes use the application's existing global authentication middleware."""
from pathlib import Path
import sqlite3
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from tools.agents.lib.investment_evidence import read_view

router = APIRouter(prefix='/api/investment-evidence', tags=['investment-evidence'])
STORE = Path(__file__).resolve().parents[1] / 'state/investment_evidence.sqlite3'


@router.get('')
def evidence_view(scope: Literal['recommendations', 'issues', 'gainers'] | None = None,
                  symbol: str | None = Query(default=None, max_length=20),
                  snapshot_id: str | None = Query(default=None, pattern='^[a-f0-9]{64}$')):
    try:
        result = read_view(STORE, scope, symbol, snapshot_id)
    except ValueError as exc:
        raise HTTPException(400, 'Invalid evidence filter') from exc
    except (sqlite3.Error, OSError) as exc:
        raise HTTPException(503, 'Evidence store unavailable; previous analysis may be stale') from exc
    if snapshot_id and result['snapshot'] is None:
        raise HTTPException(404, 'Evidence snapshot not found')
    return result


@router.get('/history')
def evidence_history():
    result = evidence_view(scope=None, symbol=None, snapshot_id=None)
    return {k: result[k] for k in ('status', 'history', 'corrections')}
