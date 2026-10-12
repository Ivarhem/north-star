"""Synthetic contracts mirror inspected producers; these are not market findings."""
import copy
import json
import sqlite3
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from tools.agents.lib import investment_evidence as e

AT = '2026-09-08T12:00:00+00:00'
ROOT = Path(__file__).resolve().parents[1]


def sample_inputs():
    # Explicit synthetic provider contract. Legacy captured_at is collection time,
    # so precise provider observations must be supplied independently in fixtures.
    age_contract = {'version': 'synthetic-v1', 'source_ref': 'https://example.invalid/fixture-contract', 'max_age_seconds': 43200}
    source = {'source_id': 'synthetic-news-1', 'revision': 1, 'title': '합성 기업 공급 차질 발표',
              'url': 'https://example.invalid/synthetic/supply', 'published_at': '2026-09-08T10:00:00+00:00'}
    issue = {'issue_id': 'synthetic-event-1', 'revision': 1, 'type': 'news_first_market_issue',
             'label': '합성 공급 차질', 'expected_impact': 'negative', 'impact_score': 91,
             'mentioned_symbols': ['005930.KS'], 'sources': [source],
             'narrative': '합성 입력: 공급 차질 영향은 원문 확인 필요',
             'price_confirmation': {'avg_1d_return_pct': 9.4, 'avg_volume_spike': 2.3, 'as_of': AT}}
    inputs = {
        'recommendations': {'run_at': '2026-09-08T01:00:00+00:00', 'items': [
            {'symbol': '005930.KS', 'name': '합성 기업 A', 'market': 'KR', 'action': 'watch',
             'recommendation_history_id': 42, 'recommendation_reason': '합성 기존 gated 관찰 사유',
             'analysis_price': 71000, 'analysis_price_date': AT,
             'technical_risk_context': {'atr14_pct': 5.3, 'adx14': 26.2, 'mfi14': 84, 'cmf20': -0.15,
                                        'return_5d_pct': 12.5, 'return_20d_pct': 22, 'volume_surge_vs_20d': 2.3}}],
            'research_watch_items': []},
        'issues': {'run_at': AT, 'issues': [dict(copy.deepcopy(issue), issue_id='synthetic-cluster-1',
                    type='dynamic_market_issue_cluster', affected_symbols=['005930.KS'], mentioned_symbols=[],
                    members=[{'symbol': '005930.KS', 'latest_date': AT, 'return_1d_pct': 9.4, 'volume_spike': 2.3}])]},
        'news': {'run_at': AT, 'issues': [issue]},
        'gainers': {'run_at': AT, 'items': [
            {'symbol': '005930.KS', 'name': '합성 기업 A', 'market': 'KR', 'direction': 'gainer',
             'price': 77674, 'change_pct': 9.4, 'volume': 2500000, 'captured_at': AT,
             'source': 'naver_sise_rise', 'data_timing': 'intraday_or_delayed_provisional'},
            {'symbol': 'ABC', 'name': '합성 무관 기업', 'market': 'US', 'direction': 'gainer',
             'price': 12, 'change_pct': 8, 'captured_at': AT},
            {'symbol': 'LOSS', 'direction': 'loser', 'price': 4, 'change_pct': -5}]}}
    for scope in ('issues', 'news'):
        for row in inputs[scope]['issues']:
            for src in row['sources']:
                src['validity_contract'] = age_contract.copy()
            row['price_confirmation'].update(market='KR', source_kind='intraday_price', validity_contract=age_contract.copy())
            for member in row.get('members', []):
                member.update(market='KR', source_kind='intraday_price', validity_contract=age_contract.copy())
    for scope in ('recommendations', 'gainers'):
        for row in inputs[scope]['items']:
            row.update(source_kind='intraday_price', validity_contract=age_contract.copy())
            if scope == 'gainers':
                row['provider_timestamp'] = row.get('captured_at')
    return inputs


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.store = self.path / 'evidence.sqlite3'
        self.inputs = sample_inputs()

    def run_it(self, inputs=None, at=AT):
        return e.run(self.store, lambda: inputs if inputs is not None else self.inputs, at)

    def view(self, **kwargs):
        return e.read_view(self.store, at=AT, **kwargs)

    def test_shared_source_once_and_three_connected_scopes(self):
        receipt = self.run_it()
        self.assertEqual(receipt['state'], 'updated')
        self.assertEqual(receipt['metrics']['unique_new_sources'], 1)
        data = self.view()['snapshot']
        self.assertEqual(len(data['sources']), 1)
        self.assertEqual(set(r['scope'] for r in data['records']), set(e.SCOPES))
        rec = next(r for r in data['records'] if r['scope'] == 'recommendations')
        self.assertEqual(len(rec['issue_links']), 2)
        self.assertEqual(rec['source_ids'], [data['sources'][0]['id']])
        self.assertNotIn('LOSS', [r.get('symbol') for r in data['records']])

    def test_nine_daily_calls_only_analyze_once(self):
        self.run_it()
        with patch.object(e, 'build', side_effect=AssertionError('must not analyze unchanged input')):
            for _ in range(8):
                receipt = self.run_it()
                self.assertEqual(receipt['state'], 'checked_no_change')
                self.assertEqual(receipt['metrics']['model_calls'], 0)
        self.assertEqual(len(self.view()['history']), 1)

    def test_concurrent_calls_publish_once(self):
        # Pre-create schema as production would; concurrent first creation is tested separately.
        e.connect(self.store).close()
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.run_it(), range(9)))
        self.assertEqual(sum(r['state'] == 'updated' for r in results), 1)
        self.assertEqual(sum(r['state'] == 'checked_no_change' for r in results), 8)
        self.assertEqual(len(self.view()['history']), 1)

    def test_revisions_history_and_original_rationale_preserved(self):
        first = self.run_it()
        original = self.view()['snapshot']
        for scope in ('issues', 'news'):
            src = self.inputs[scope]['issues'][0]['sources'][0]
            src.update(title='합성 정정: 공급 차질 규모 축소', revision=2, correction_note='규모 정정')
        second = self.run_it(at='2026-09-08T12:10:00+00:00')
        latest = self.view()['snapshot']
        self.assertNotEqual(first['snapshot_id'], second['snapshot_id'])
        self.assertEqual(original['sources'][0]['id'], latest['sources'][0]['id'])
        self.assertEqual(latest['sources'][0]['revision'], 2)
        self.assertEqual(original['sources'][0]['first_seen_at'], latest['sources'][0]['first_seen_at'])
        self.assertEqual(self.view(snapshot_id=first['snapshot_id'])['snapshot']['sources'][0]['title'], '합성 기업 공급 차질 발표')
        self.assertEqual(len(self.view()['history']), 2)

    def test_later_news_unknown_dates_and_historical_sources_never_forecast(self):
        self.run_it()
        rec = self.view(scope='recommendations')['snapshot']['records'][0]
        self.assertEqual(rec['recommended_at'], '2026-09-08T01:00:00+00:00')
        self.assertEqual(rec['temporal_links'][0]['relation'], 'later_context')
        self.assertFalse(rec['pre_event_performance_eligible'])
        self.assertEqual(e.temporal_link({'published_at': '2026-09-07'}, AT), 'unknown_time')
        self.assertEqual(e.temporal_link({'published_at': '2020-01-01T00:00:00Z', 'accepted_at': AT}, '2026-09-08T01:00:00Z'), 'later_context')

    def test_technical_actual_values_and_missing_not_fabricated(self):
        self.run_it()
        rec = self.view(scope='recommendations')['snapshot']['records'][0]
        observations = {v['key']: v for v in rec['technical_observations']}
        self.assertEqual(observations['mfi14']['value'], 84)
        self.assertIn('단일 DX', observations['adx14']['period_and_basis'])
        self.assertEqual(observations['cmf20']['as_of'], AT)
        self.assertTrue(any('현재 -0.15' in x for x in rec['opposing_evidence']))
        self.assertTrue(any('80' in x for x in rec['reconsideration']))
        self.inputs['recommendations']['items'][0]['technical_risk_context'] = {}
        self.run_it()
        rec = self.view(scope='recommendations')['snapshot']['records'][0]
        self.assertEqual(rec['technical_observations'], [])
        self.assertTrue(any('수치 미제공' in x for x in rec['unknowns']))

    def test_positive_importance_negative_impact_and_news_price_disagreement(self):
        self.run_it()
        issue = self.view(scope='issues')['snapshot']['records'][0]
        self.assertEqual(issue['importance'], 91)
        self.assertEqual(issue['expected_impact'], 'negative')
        self.assertIn('호재 점수가 아닙니다', issue['interpretation'])
        self.assertTrue(any('상충' in line for line in issue['opposing_evidence']))

    def test_gainer_unknown_cause_exact_symbol_and_no_implicit_recommendation(self):
        self.inputs['news']['issues'][0]['mentioned_symbols'] = ['XABC', '005930.KS']
        self.run_it()
        view = self.view(scope='gainers', sym='ABC')
        record = view['snapshot']['records'][0]
        self.assertEqual(record['cause_status'], 'unknown')
        self.assertEqual(record['issue_links'], [])
        self.assertFalse(record['pre_event_performance_eligible'])
        self.assertEqual(self.view(sym='005930')['snapshot']['records'], [])
        with self.assertRaises(ValueError):
            self.view(scope='arbitrary')

    def test_missing_empty_stale_future_are_distinct_and_last_complete_preserved(self):
        first = self.run_it()
        missing = copy.deepcopy(self.inputs)
        missing['news'] = None
        receipt = self.run_it(missing)
        self.assertEqual(receipt['state'], 'partial')
        self.assertEqual(self.view()['snapshot']['id'], first['snapshot_id'])
        self.assertEqual(self.view()['status']['coverage']['issues']['state'], 'unavailable')
        empty = {k: {'run_at': AT, 'status': 'ok', field: []} for k, (_, field) in e.INPUTS.items()}
        self.assertEqual(self.run_it(empty)['state'], 'updated')
        self.assertTrue(all(v['state'] == 'empty' for v in self.view()['snapshot']['coverage'].values()))
        stale = e.read_view(self.store, at='2026-09-11T12:00:00Z')
        self.assertEqual(stale['status']['coverage']['gainers']['inputs']['gainers']['state'], 'stale')
        self.assertEqual(e.freshness('2026-10-01T00:00:00Z', AT)['state'], 'future_time')

    def test_corrupted_input_or_analysis_failure_preserves_previous_snapshot(self):
        first = self.run_it()
        self.inputs['news']['issues'] = 'bad'
        self.assertEqual(self.run_it()['state'], 'failed')
        self.assertEqual(self.view()['snapshot']['id'], first['snapshot_id'])
        self.inputs = sample_inputs()
        self.inputs['gainers']['items'][0]['volume'] = 2700000  # Change analysis input, not wrapper check time.
        with patch.object(e, 'build', side_effect=RuntimeError('secret raw payload')):
            result = self.run_it()
        self.assertEqual(result['state'], 'failed')
        self.assertNotIn('secret', json.dumps(self.view()))
        self.assertEqual(self.view()['snapshot']['id'], first['snapshot_id'])

    def test_allowlist_and_readonly_latest_artifact_adapter(self):
        db = self.path / 'upstream.sqlite3'
        with sqlite3.connect(db) as conn:
            conn.execute('CREATE TABLE latest_artifacts(artifact_key TEXT,payload_json TEXT,updated_at TEXT)')
            for key, (name, _) in e.INPUTS.items():
                self.inputs[key]['private_holdings'] = {'account_number': 'synthetic-secret'}
                conn.execute('INSERT INTO latest_artifacts VALUES(?,?,?)', (name, json.dumps(self.inputs[key]), AT))
        before = db.read_bytes()
        receipt = e.run(self.store, lambda: e.read_inputs(db, self.path / 'missing'), AT)
        self.assertEqual(receipt['state'], 'updated')
        self.assertEqual(db.read_bytes(), before)
        self.assertNotIn('synthetic-secret', json.dumps(self.view()))
        mirrors = self.path / 'mirrors'
        mirrors.mkdir()
        (mirrors / 'market_news_issue_scout_latest.json').write_text('{corrupt')
        self.assertEqual(e.run(self.store, lambda: e.read_inputs(None, mirrors), AT)['state'], 'failed')

    def test_untrusted_urls_and_owner_correction_append_only(self):
        for url in ['javascript:alert(1)', 'data:text/html,x', 'https://name:secret@example.com', 'https://example.com/\nfoo']:
            self.assertIsNone(e.safe_url(url))
        self.run_it()
        rec = self.view(scope='recommendations')['snapshot']['records'][0]
        e.add_correction(self.store, rec['id'], '합성 owner 정정: 회사 관계 미확인', 'fixture-owner')
        self.assertEqual(self.view()['snapshot']['records'][2], rec)
        self.assertEqual(len(self.view()['corrections']), 1)
        with self.assertRaises(ValueError):
            e.add_correction(self.store, 'bad', 'test', 'owner')

    def test_not_run_and_degraded_producer(self):
        self.assertEqual(self.view()['status']['state'], 'not_run')
        self.inputs['news']['contract'] = {'status': 'degraded'}
        self.assertEqual(self.run_it()['state'], 'partial')
        self.assertFalse(self.view()['snapshot']['complete'])

    def test_return_to_prior_input_does_not_reanalyze(self):
        original = copy.deepcopy(self.inputs)
        first = self.run_it()
        self.inputs['gainers']['items'][0]['volume'] = 2700000
        self.run_it()
        with patch.object(e, 'build', side_effect=AssertionError('cached revision')):
            self.assertEqual(self.run_it(original)['state'], 'checked_no_change')
        self.assertEqual(self.view()['snapshot']['id'], first['snapshot_id'])

    def test_source_aliases_and_missing_optional_metadata_merge_once(self):
        self.inputs['issues']['issues'][0]['sources'][0].pop('published_at')
        self.inputs['issues']['issues'][0]['sources'][0]['source_id'] = 'second-producer-id'
        self.assertEqual(self.run_it()['state'], 'updated')
        source = self.view()['snapshot']['sources'][0]
        self.assertEqual(source['published_at'], '2026-09-08T10:00:00+00:00')
        self.assertEqual({a['upstream_id'] for a in source['upstream_aliases']}, {'second-producer-id', 'synthetic-news-1'})

    def test_conflicting_same_source_revision_isolates_source_and_retains_complete(self):
        first = self.run_it()
        self.inputs['issues']['issues'][0]['sources'][0]['title'] = '다른 정정본'
        receipt = self.run_it()
        self.assertEqual(receipt['state'], 'partial')
        self.assertEqual(self.view()['snapshot']['id'], first['snapshot_id'])
        partial = self.view(snapshot_id=receipt['snapshot_id'])['snapshot']
        self.assertTrue(partial['source_errors'])
        self.assertEqual(len(partial['records']), 5)

    def test_simultaneous_first_run_schema_creation_is_safe(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.run_it(), range(4)))
        self.assertEqual(sum(r['state'] == 'updated' for r in results), 1)

    def test_unrelated_payload_changes_do_not_trigger_analysis(self):
        self.run_it()
        self.inputs['recommendations']['unrelated_metrics'] = {'private': 'excluded'}
        with patch.object(e, 'build', side_effect=AssertionError('irrelevant changes')):
            self.assertEqual(self.run_it()['state'], 'checked_no_change')

    def test_aftermarket_review_succeeds_even_when_evidence_fails(self):
        # Execute the actual added shell stage with a failing local worker stub.
        script = (ROOT / 'scripts/run_aftermarket_review_cron.sh').read_text()
        stage = script[script.index('# Independent evidence stage:'):]
        fake = self.path / '.venv/bin/python'
        fake.parent.mkdir(parents=True)
        fake.write_text('#!/bin/sh\nexit 9\n'); fake.chmod(0o700)
        result = subprocess.run(['bash', '-c', 'set -euo pipefail\n' + stage + '\nprintf review_success'], cwd=self.path, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn('review_success', result.stdout)
        self.assertIn('performance review preserved', result.stderr)

    def test_actual_original_review_output_survives_failed_evidence_stage(self):
        from tools.agents import recommendation_outcome_tracker_agent as tracker
        app = self.path / 'app'
        (app / 'static').mkdir(parents=True)
        temporary = self.path / 'legacy-tmp'
        temporary.mkdir()
        def local_path(value):
            value = Path(value)
            return temporary / value.name if value.parent == Path('/tmp') else value
        conn = sqlite3.connect(':memory:')
        conn.row_factory = sqlite3.Row
        self.addCleanup(conn.close)
        conn.execute('CREATE TABLE recommendation_evaluation_outcomes(id INTEGER, horizon_days INTEGER, evaluation_date TEXT, status TEXT, event TEXT, excess_return_pct REAL)')
        conn.execute("INSERT INTO recommendation_evaluation_outcomes VALUES(1,20,'2026-01-01','complete','timeout',0)")
        with patch.object(tracker, 'ROOT', app), patch.object(tracker, 'Path', local_path), \
             patch.object(tracker, 'build_organization_efficiency_review', return_value={'decision_counts': {}}), \
             patch.object(tracker, 'after_market_ready', return_value=True):
            packet = tracker.build_aftermarket_review(conn, {'complete_count': 1, 'pending_count': 0})
        previous = (app / 'static/recommendation_aftermarket_review_last_ready.json').read_bytes()
        self.assertTrue(packet['ready'])
        self.assertEqual(packet['recommendation_performance']['summary']['recent_complete_checked'], 1)
        self.inputs['news'] = {'issues': 'corrupt'}
        self.assertEqual(self.run_it()['state'], 'failed')
        self.assertEqual((app / 'static/recommendation_aftermarket_review_last_ready.json').read_bytes(), previous)


if __name__ == '__main__':
    unittest.main()
