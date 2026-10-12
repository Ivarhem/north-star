"""Commit daily evidence inside the existing pipeline process and SQLite lock."""
from . import investment_evidence as evidence
from .pipeline_state import result_state, recommendation_aggregation, run_identity


def publish(store, loader, steps, config, run_id, integrity, *, at=None, policy=None, before_commit=None):
    clock = evidence.now if at is None else None
    at = at or evidence.now()
    # Read inside evidence's BEGIN IMMEDIATE ownership boundary.
    guard = {'state': 'unknown', 'run_id': run_id, 'reason': 'required_protection_unverified'}

    def checked_inputs():
        inputs = loader()
        recommendations = inputs.get('recommendations') or {}
        report = {'steps': steps, 'status': 'ok', 'pipeline_run_id': run_id,
                  'run_at': at, 'recommendations_summary': recommendation_aggregation(recommendations),
                  'integrity_summary': integrity,
                  'runtime_writer_summary': {'unexpected_count': sum((s.get('runtime_writer_audit') or {}).get('unexpected_count', 0) for s in steps)}}
        state = result_state(report, config)
        reasons = []
        if state['required_gates'] != 'passed':
            reasons.append('required_gates_' + state['required_gates'])
        if state['safety'] != 'passed':
            reasons.append('integrity_' + state['safety'])
        if state['runtime_writer_audit']['unexpected_count']:
            reasons.append('undeclared_writer')
        if not run_id or run_identity(recommendations) != run_id:
            reasons.append('recommendation_run_identity_unverified')
        if state['recommendation_count'] is None:
            reasons.append('recommendation_count_unknown')
        guard.update(state='blocked' if reasons else 'passed', reason=';'.join(reasons) or 'required_execution_and_safety_passed',
                     required_failures=[s.get('agent') for s in state['required_failures']],
                     missing_required_stages=state['missing_required_stages'],
                     required_consumer_failures=state['required_consumer_failures'])
        return inputs

    receipt = evidence.run(store, checked_inputs, at, policy=policy, guard=guard, before_commit=before_commit, clock=clock)
    failed = receipt.get('state') == 'failed'
    return {'agent': 'core_daily_publication', 'status': 'failed_optional' if failed else ('ok' if receipt.get('current_usable') else 'degraded'),
            'required': False, 'returncode': 1 if failed else 0,
            'process_status': 'failed' if failed else 'succeeded',
            'semantic_status': 'failed' if failed else ('ok' if receipt.get('current_usable') else 'partial'),
            'executed': True,
            'run_id': run_id, 'run_at': at, 'receipt': receipt,
            'started_at': at, 'ended_at': receipt.get('commit_completed_at') or (clock() if clock else at),
            'publication_state': 'published' if receipt.get('current_usable') else 'partial_or_retained',
            'stage_metadata': {'writes': ['state/investment_evidence.sqlite3'],
                               'consumes': [key + '.json' for key, _ in evidence.INPUTS.values()],
                               'execution': 'normal', 'lifecycle': 'active'}}
