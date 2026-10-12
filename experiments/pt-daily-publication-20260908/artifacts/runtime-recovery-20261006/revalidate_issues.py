"""One-off operator recovery of issues from the exact saved source bundle.

Uses the existing execution lease, independent validation, outbox and publisher.
No source collection, quote calls, new selection, TTL changes or order endpoints.
"""
import json
import os
from pathlib import Path
import sqlite3
import sys

ROOT = Path('/service/services/paper_trader_releases/terminal-20260918-modular-seeds-01')
BACKUP = Path('/home/clawd/paper-trader-recovery-20261006')
RUN = '20807439ac6740feae180b5b0ce3733a'
sys.path.insert(0, str(ROOT))
from terminal import analysis_store, execution, publication, service, universe_store
from terminal.analysis import analyze
from terminal.domain import identity, utcnow
from terminal.ingestion import normalize
from terminal.producer import produce
from terminal.session_calendar import evaluation_policy


def protected_snapshot(db):
    with sqlite3.connect('file:' + str(db) + '?mode=ro', uri=True) as conn:
        conn.execute('PRAGMA query_only=ON')
        return {table: conn.execute(
            'SELECT * FROM ' + table + " WHERE scope IN ('recommendations','gainers') ORDER BY scope"
        ).fetchall() for table in ('pointers', 'attempts')}


def worker():
    if not execution.inherited_lease(ROOT):
        raise ValueError('owned_execution_required')
    a, r = ROOT / 'state/terminal/analysis.sqlite3', ROOT / 'state/terminal/read.sqlite3'
    before = protected_snapshot(r)
    saved = universe_store.get(a, 'universe_runs', RUN)
    envelope = normalize(produce(saved['bundle']))
    with sqlite3.connect('file:' + str(a) + '?mode=ro', uri=True) as conn:
        original_hash = conn.execute('SELECT input_hash FROM runs WHERE id=?', (RUN,)).fetchone()[0]
    if envelope['run_id'] != RUN or identity(envelope) != original_hash:
        raise ValueError('original_envelope_mismatch')
    policy = service.load_policy(ROOT / 'configs/terminal-policy.json')
    now = utcnow()
    verified = analysis_store.verified_calendar(a, envelope.get('calendar_evidence'), policy, RUN, now)
    time_policy = evaluation_policy(policy, envelope.get('calendar_evidence'), RUN, now, verified)
    context = universe_store.verified_context(a, envelope, policy, time_policy)
    candidates = analyze(envelope, policy, now, calendar_verified=verified, universe_context=context)
    issues = [candidate for candidate in candidates if candidate['scope'] == 'issues']
    if len(issues) != 1:
        raise ValueError('issues_candidate_missing')
    ids = analysis_store.stage(a, envelope, issues)
    candidate = analysis_store.candidate(a, ids[0])
    receipt = publication.publish(r, candidate, as_of=now)
    analysis_store.acknowledge(a, ids[0], receipt)
    if protected_snapshot(r) != before:
        raise ValueError('unrelated_scope_changed')
    result = {'operation': 'issues_only_revalidation', 'pipeline_run_id': RUN,
              'batch_execution_id': os.environ['PT_RESEARCH_EXECUTION_ID'],
              # The original overall run has legitimate partial exclusions.
              'status': 'partial' if receipt['outcome'] in ('published', 'partial', 'zero') else 'failed',
              'receipt': receipt, 'original_envelope_hash_verified': True,
              'protected_scopes_unchanged': True, 'provider_calls': 0,
              'eligible_count': len(candidate['records']), 'excluded_count': len(candidate['excluded'])}
    execution.atomic(BACKUP / 'issues-revalidation-result.json', result)
    print(json.dumps(result))
    return 0 if result['status'] == 'partial' else 1


if __name__ == '__main__':
    if sys.argv[1:] == ['--worker']:
        raise SystemExit(worker())
    if sys.argv[1:]:
        raise SystemExit('unexpected_arguments')
    raise SystemExit(execution.supervise(
        ROOT, [sys.executable, '-B', str(Path(__file__).resolve()), '--worker'], timeout=240,
        report_path=BACKUP / 'issues-revalidation-result.json'))
