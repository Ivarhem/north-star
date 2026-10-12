"""Synthetic regressions. Never start the pipeline or consult a runtime DB."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from tools.agents.lib.feature_state import feature_state, feature_view, read_feature_artifact
from tools.agents.lib.stage_manifest import load_pipeline_config, declared_stage_metadata, STAGE_DECLARATIONS, RUNTIME_WRITER_AUDIT_IGNORES
from tools.agents.lib.pipeline_state import build_pipeline_state, apply_pipeline_state, queue_state, instant
from scripts.pipeline_status import finalize, waiting_status

ROOT = Path(__file__).resolve().parents[1]
AT = '2026-09-08T08:31:56.832996+00:00'
RUN = '2026-09-08T08:15:05.844659+00:00'
FAIL = '2026-09-08T18:15:03+09:00'


def report_fixture():
    config = load_pipeline_config()
    steps = [{'agent': name, 'required': True, 'status': 'ok', 'returncode': 0}
             for name in config['agents'] if declared_stage_metadata(config, name)['required'] or declared_stage_metadata(config, name).get('recommendation_gate')]
    for row in steps:
        row['outputs'] = {path: {'contract': {'status': 'ok'}} for path in declared_stage_metadata(config, row['agent']).get('produces', [])}
    return {'pipeline_run_id': RUN, 'started_at': RUN, 'run_at': AT, 'status': 'ok', 'steps': steps,
            'recommendations_summary': {'item_count': 0, 'trade_eligible_count': 0},
            'integrity_summary': {'status': 'ok', 'problem_count': 0},
            'freshness_summary': {'state': 'fresh'}, 'runtime_writer_summary': {'unexpected_count': 0}}


def shadow_fixture():
    value = {'run_at': '2026-05-29T04:20:38.655089+00:00', 'candidate_count': 435,
             'items': [{'symbol': f'SYN{i}'} for i in range(10)], 'real_trading': False,
             'policy': {key: False for key in ['active_recommendation_eligible', 'external_publish', 'broker_sync', 'copy_trading']}}
    return {p: copy.deepcopy(value) for p in STAGE_DECLARATIONS['shadow_recommendations']['produces']}


class LifecycleTests(unittest.TestCase):
    def test_inactive_absence_is_not_applicable(self):
        c = load_pipeline_config()
        artifacts = {p: {'_missing': True} for p in STAGE_DECLARATIONS['shadow_recommendations']['produces']}
        for execution in ['default_off', 'retired', 'manual_only']:
            c['agents']['shadow_recommendations']['execution'] = execution
            view = feature_state(c, 'shadow_recommendations', artifacts)
            self.assertEqual(view['status'], 'not_applicable')
            self.assertEqual(view['problems'], [])
            self.assertTrue(view['reason'])

    def test_active_and_manual_absence_block(self):
        c = load_pipeline_config()
        artifacts = {p: {'_missing': True} for p in STAGE_DECLARATIONS['shadow_recommendations']['produces']}
        self.assertEqual(feature_state(c, 'shadow_recommendations', artifacts, executed=True)['status'], 'blocked')
        c['agents']['shadow_recommendations']['execution'] = 'normal'
        self.assertEqual(feature_state(c, 'shadow_recommendations', artifacts)['status'], 'blocked')

    def test_every_explicit_unsafe_or_missing_guard_blocks_even_disabled(self):
        c = load_pipeline_config()
        for path in STAGE_DECLARATIONS['shadow_recommendations']['produces']:
            for field in STAGE_DECLARATIONS['shadow_recommendations']['required_false']:
                for bad in [True, None, 0, 'false']:
                    artifacts = shadow_fixture()
                    target = artifacts[path]
                    parts = field.split('.')
                    for part in parts[:-1]:
                        target = target[part]
                    target[parts[-1]] = bad
                    self.assertEqual(feature_state(c, 'shadow_recommendations', artifacts)['status'], 'blocked', (field, bad))
        self.assertEqual(feature_state(c, 'shadow_recommendations', {p: {'_read_error': 'synthetic parse failure'} for p in shadow_fixture()})['status'], 'blocked')

    def test_config_error_and_malformed_artifacts_fail_closed(self):
        self.assertEqual(feature_state({'_read_error': 'missing config'}, 'shadow_recommendations', shadow_fixture())['status'], 'blocked')
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'artifact.json'
            self.assertTrue(read_feature_artifact(path)['_missing'])
            for value in ['null', '[]', '{bad']:
                path.write_text(value)
                self.assertIn('_read_error', read_feature_artifact(path))

    def test_disabled_old_results_preserved_not_current_counts(self):
        artifacts = shadow_fixture()
        original = copy.deepcopy(artifacts)
        view = feature_view(load_pipeline_config(), 'shadow_recommendations', artifacts)
        self.assertEqual(view['items'], [])
        self.assertIsNone(view['candidate_count'])
        self.assertEqual(view['history']['candidate_count'], 435)
        self.assertEqual(len(view['history']['items']), 10)
        self.assertEqual(view['history']['run_at'], '2026-05-29T04:20:38.655089+00:00')
        self.assertEqual(artifacts, original)

    def test_active_safe_result_included(self):
        c = load_pipeline_config(); c['agents']['shadow_recommendations']['execution'] = 'normal'
        self.assertEqual(len(feature_view(c, 'shadow_recommendations', shadow_fixture())['items']), 10)


class StateTests(unittest.TestCase):
    def test_waiting_does_not_overwrite_running_or_last_good(self):
        report = report_fixture()
        waiting = waiting_status(report, {}, at=FAIL, reason='load > 4.0')
        self.assertEqual(waiting['status'], 'waiting')
        self.assertFalse(waiting['state_model']['last_attempt']['execution_started'])
        self.assertEqual(waiting['state_model']['last_valid_result']['run_id'], RUN)
        running = apply_pipeline_state({}, build_pipeline_state(report, attempt={'run_id': 'synthetic-running', 'state': 'running', 'started_at': FAIL, 'completed_at': None}))
        skipped = waiting_status(report, running, at=FAIL, reason='pipeline already running')
        self.assertEqual(skipped['status'], 'running')
        self.assertEqual(skipped['state_model']['last_attempt']['run_id'], 'synthetic-running')

    def test_required_output_missing_is_a_real_stage_failure(self):
        from types import SimpleNamespace
        from tools.agents import research_pipeline_agent as pipeline
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            output = str(Path(tmp) / 'missing.json')
            with patch.object(pipeline, 'run_stage_process', return_value=SimpleNamespace(returncode=0, stdout='', stderr='')), patch.object(pipeline, 'runtime_artifact_snapshot', return_value={}), patch.object(pipeline, 'save_agent_run_artifact'):
                step = pipeline.run_agent('synthetic_required', ['no-command-executed'], [output], required=True)
            self.assertEqual(step['status'], 'failed_required')
            self.assertNotEqual(step['returncode'], 0)
            self.assertTrue(any('missing/unreadable' in w for w in step['warnings']))

    def test_unsafe_disabled_output_blocks_shared_safety(self):
        report = report_fixture()
        report['shadow_recommendations_summary'] = {'feature_state': {'status': 'blocked'}}
        result = build_pipeline_state(report)['result']
        self.assertEqual(result['safety'], 'blocked')
        self.assertEqual(result['publication'], 'blocked')

    def test_later_failure_never_borrows_previous_identity(self):
        report = report_fixture()
        previous = {'last_ok_at': AT, 'last_run_at': AT, 'last_fail_at': FAIL, 'status': 'failed'}
        model = build_pipeline_state(report, previous)
        self.assertEqual(model['status'], 'failed')
        self.assertIsNone(model['last_attempt']['run_id'])
        self.assertEqual(model['last_valid_result']['run_id'], RUN)
        self.assertEqual(model['last_valid_result']['completed_at'], AT)
        self.assertEqual(model['last_failure']['completed_at'], FAIL)
        self.assertFalse(model['result_is_current_attempt'])
        self.assertEqual(model['publication'], 'blocked')

    def test_older_full_report_cannot_replace_newer_valid_compact_result(self):
        newer = report_fixture()
        newer.update(pipeline_run_id='synthetic-newer', run_at='2026-09-08T10:00:00Z')
        previous = apply_pipeline_state(newer, build_pipeline_state(newer))
        model = build_pipeline_state(report_fixture(), previous)
        self.assertEqual(model['last_valid_result']['run_id'], 'synthetic-newer')
        self.assertFalse(model['result_is_current_attempt'])
        self.assertEqual(model['publication'], 'unknown')

    def test_registration_does_not_rewrite_analysis_or_version(self):
        report = report_fixture()
        first = build_pipeline_state(report)
        report['_db_updated_at'] = '2026-09-08T09:45:19+00:00'
        second = build_pipeline_state(report)
        self.assertEqual(first, second)
        api = apply_pipeline_state(report, second)
        self.assertEqual(api['state_model']['result']['completed_at'], AT)
        self.assertEqual(api['storage']['stored_at'], report['_db_updated_at'])
        self.assertIsNone(api['state_model']['result']['data_as_of'])
        self.assertIsNone(instant('2026-09-08'))
        self.assertIsNone(instant('2026-09-08T09:00:00'))

    def test_optional_failures_and_required_consumer_are_visible(self):
        report = report_fixture()
        report['steps'] += [
            {'agent': 'recommendation_market_context', 'status': 'failed_optional', 'required': False, 'returncode': 124, 'warnings': ['timeout after 60 seconds'], 'produces': ['/tmp/recommendation_market_context_latest.json']},
            {'agent': 'fund_admission_replay', 'status': 'failed_optional', 'required': False, 'returncode': 1, 'warnings': ['undeclared runtime writer /tmp/opendart_financials_latest.json']}]
        report['runtime_writer_summary'] = {'unexpected_count': 1, 'unexpected_stages': ['fund_admission_replay']}
        model = build_pipeline_state(report)
        self.assertEqual(model['status'], 'partial')
        self.assertEqual(len(model['result']['optional_failures']), 2)
        self.assertEqual(model['result']['core_result'], 'present')
        self.assertEqual(model['result']['required_gates'], 'blocked')
        self.assertEqual(model['result']['publication'], 'blocked')
        self.assertTrue(model['result']['required_consumer_failures'])
        self.assertEqual(model['result']['runtime_writer_audit']['unexpected_count'], 1)

    def test_optional_failure_without_required_consumer_preserves_core(self):
        report = report_fixture()
        report['steps'].append({'agent': 'fund_admission_replay', 'status': 'failed_optional', 'required': False, 'returncode': 1})
        model = build_pipeline_state(report)
        self.assertEqual(model['status'], 'partial')
        self.assertIsNotNone(model['last_valid_result'])
        self.assertEqual(model['result']['recommendation_count'], 0)

    def test_required_failure_missing_gate_and_unsafe_are_not_success(self):
        for kind in ['failed', 'missing', 'unsafe']:
            report = report_fixture()
            if kind == 'failed':
                report['steps'][0].update(status='failed_optional', required=False, returncode=1)
            elif kind == 'missing':
                report['steps'] = []
            else:
                report['integrity_summary']['problem_count'] = 1
            model = build_pipeline_state(report)
            self.assertNotEqual(model['status'], 'ok')
            self.assertNotEqual(model['result']['publication'], 'ready')

    def test_wrapper_preserves_success_version_and_timeout_is_new_attempt(self):
        report = report_fixture(); report['wrapper_started_at'] = RUN
        model = build_pipeline_state(report)
        payload = apply_pipeline_state(report, model)
        success = finalize(payload, payload, returncode=0, started_at=RUN, ended_at=FAIL)
        self.assertEqual(success['state_model'], model)
        failed = finalize(payload, payload, returncode=124, started_at=FAIL, ended_at='2026-09-08T09:45:03Z', error='timeout')
        self.assertEqual(failed['status'], 'failed')
        self.assertIsNone(failed['state_model']['last_attempt']['run_id'])
        self.assertEqual(failed['state_model']['last_valid_result']['run_id'], RUN)

    def test_running_waiting_and_unknown_counts_are_independent(self):
        for state in ['running', 'waiting', 'failed', 'unknown']:
            model = build_pipeline_state(report_fixture(), attempt={'run_id': 'synthetic-new', 'state': state, 'started_at': FAIL, 'completed_at': None})
            self.assertEqual(model['status'], state)
            self.assertEqual(model['result']['recommendation_count'], 0)
        empty = build_pipeline_state({})
        self.assertEqual(empty['status'], 'unknown')
        self.assertIsNone(empty['result']['recommendation_count'])

    def test_failure_history_survives_next_success(self):
        old = build_pipeline_state(report_fixture(), {'last_fail_at': '2026-09-08T07:00:00Z'})
        self.assertEqual(old['status'], 'ok')
        self.assertEqual(old['last_failure']['completed_at'], '2026-09-08T07:00:00Z')
        legacy = report_fixture(); legacy.pop('pipeline_run_id')
        self.assertIsNone(build_pipeline_state(legacy)['result']['run_id'])

    def test_queue_requires_success_and_complete_inputs(self):
        self.assertIsNone(queue_state({}, [])['count'])
        guardian = {key: [] for key in ['action_queue', 'patch_proposals', 'approval_required', 'classified_findings']}
        guardian['contract'] = {'status': 'ok'}
        self.assertEqual(queue_state(guardian, [])['count'], 0)
        guardian['contract']['status'] = 'failed'
        self.assertIsNone(queue_state(guardian, [])['count'])

    def test_writer_audit_remains_enforced(self):
        from tools.agents.research_pipeline_agent import runtime_writer_audit
        meta = declared_stage_metadata(load_pipeline_config(), 'fund_admission_replay')
        audit = runtime_writer_audit('fund_admission_replay', meta, [], {}, {'/tmp/opendart_financials_latest.json': {'mtime': 1}})
        self.assertEqual(audit['enforcement'], 'block')
        self.assertEqual(audit['unexpected_writes'], ['/tmp/opendart_financials_latest.json'])


class APITests(unittest.TestCase):
    def test_legacy_shadow_summary_is_history_before_first_new_run(self):
        from tools.agents.lib.feature_state import historical_summary
        original = {'run_at': '2026-05-29T04:20:38.655089+00:00', 'candidate_count': 435, 'item_count': 10}
        view = historical_summary(load_pipeline_config(), 'shadow_recommendations', original)
        self.assertEqual(view['item_count'], 0)
        self.assertEqual(view['history'], original)
        self.assertIsNone(view['candidate_count'])

    def test_http_auth_root_path_and_status_views_with_synthetic_inputs(self):
        from dataclasses import replace
        from fastapi.testclient import TestClient
        from app import main
        report = report_fixture()
        payload = apply_pipeline_state(report, build_pipeline_state(report))
        values = {'/tmp/research_pipeline_latest.json': payload, '/tmp/research_pipeline_status.json': payload}
        with patch.object(main, 'settings', replace(main.settings, app_root_path='/paper-trader')), patch.object(main, 'auth_users_enabled', return_value=True), patch.object(main, 'current_auth_user', return_value=None) as user, patch.object(main, 'latest_research_org_report', return_value=None), patch.object(main, 'latest_domain_supervisors', return_value={}), patch.object(main, 'read_tmp_json', side_effect=lambda path, fallback, **kw: copy.deepcopy(values.get(path, fallback))):
            # No context manager: intentionally do not run the production DB lifespan.
            client = TestClient(main.app, root_path='/paper-trader')
            try:
                for route in ['/api/research/pipeline/latest', '/api/research/org/brief/latest', '/api/investment-evidence']:
                    self.assertEqual(client.get('/paper-trader' + route).status_code, 401)
                response = client.get('/paper-trader/monitor', follow_redirects=False)
                self.assertEqual(response.status_code, 303)
                self.assertTrue(response.headers['location'].startswith('/paper-trader/login'))
                user.return_value = {'username': 'synthetic-test'}
                full = client.get('/paper-trader/api/research/pipeline/latest?detail=full')
                compact = client.get('/paper-trader/api/research/pipeline/latest?detail=compact')
                self.assertEqual(full.status_code, 200)
                self.assertEqual(full.json()['state_model'], compact.json()['state_model'])
                self.assertEqual(client.get('/paper-trader/api/research/pipeline/latest?detail=invalid').status_code, 422)
            finally:
                client.close()

    def test_recommendation_unknown_and_confirmed_zero_contract(self):
        from app.main import compact_recommendation_response
        unknown = compact_recommendation_response({})
        self.assertIsNone(unknown['item_count'])
        self.assertEqual(unknown['decision_state']['state'], 'unknown')
        zero = compact_recommendation_response({'items': [], 'status': 'ok'})
        self.assertEqual(zero['item_count'], 0)
        self.assertEqual(zero['decision_state']['state'], 'safe_abstention')
        failed = compact_recommendation_response({'items': [], 'status': 'failed'})
        self.assertIsNone(failed['decision_state']['trade_eligible_count'])

    def test_full_compact_and_brief_share_same_version(self):
        from app import main
        report = report_fixture()
        full = apply_pipeline_state(report, build_pipeline_state(report))
        values = {'/tmp/research_pipeline_latest.json': full, '/tmp/research_pipeline_status.json': full,
                  '/tmp/context_goal_latest.json': {'status_version': 'old', 'summary': 'stale context'}}
        with patch.object(main, 'latest_research_org_report', return_value=None), patch.object(main, 'latest_domain_supervisors', return_value={}), patch.object(main, 'read_tmp_json', side_effect=lambda path, fallback, **kw: copy.deepcopy(values.get(path, fallback))):
            compact = main.get_latest_research_pipeline('compact')
            detailed = main.get_latest_research_pipeline('full')
            brief = main.get_latest_org_brief()
        self.assertEqual(compact['state_model'], detailed['state_model'])
        self.assertEqual(detailed['state_model'], brief['state_model'])
        self.assertEqual(detailed['status_version'], full['status_version'])
        self.assertNotEqual(compact.get('summary'), 'stale context')
        self.assertIsNone(brief['queue_state']['count'])

    def test_empty_org_brief_is_unknown_and_decisions_unmodified(self):
        from app.main import build_org_brief
        data = report_fixture(); original = copy.deepcopy(data)
        recs = {'items': [{'action': 'reject', 'trade_eligible': False, 'risk': 'high', 'reason': 'original evidence'}]}
        old = copy.deepcopy(recs)
        empty = build_org_brief(*[{} for _ in range(8)])
        axes = {r['id']: r for r in empty['axes']}
        self.assertEqual(axes['runtime']['state'], 'unknown')
        self.assertIsNone(axes['decision_authority']['metrics']['trade_eligible'])
        self.assertIsNone(axes['work_queue']['metrics']['open'])
        build_org_brief(data, recs, {}, {}, {}, {}, {}, {})
        self.assertEqual(data, original); self.assertEqual(recs, old)


if __name__ == '__main__':
    unittest.main()
