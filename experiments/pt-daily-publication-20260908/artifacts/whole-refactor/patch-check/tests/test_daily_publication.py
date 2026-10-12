"""24 semantic acceptance cases. All calendars, clocks, DBs and prices synthetic."""
import copy
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

from tools.agents.lib import investment_evidence as e, source_time as t, core_publication as core
from tools.agents.lib.stage_manifest import load_pipeline_config
from test_investment_evidence import sample_inputs, AT
from test_status_lifecycle import report_fixture

ROOT = Path(__file__).resolve().parents[1]


def calendar(days=('2026-09-08', '2026-09-09'), market='KR', version='test-v1'):
    return {'market': market, 'exchange_timezone': 'Asia/Seoul' if market == 'KR' else 'America/New_York',
            'version': version, 'source_ref': 'https://example.invalid/synthetic-calendar',
            'coverage_start': '2026-03-01T00:00:00Z', 'coverage_end': '2026-09-30T23:59:59Z',
            'sessions': [{'session': day, 'open_utc': day + 'T00:00:00Z', 'close_utc': day + 'T06:30:00Z'} for day in days]}


def daily(value='2026-09-08', market='KR'):
    return t.contract({'market': market}, kind='daily_bar', value=value)


class DailyPublicationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / 'evidence.sqlite3'
        self.inputs = sample_inputs()
        self.report = report_fixture()
        self.inputs['recommendations']['pipeline_run_id'] = self.report['pipeline_run_id']

    def publish(self, **kwargs):
        return core.publish(self.db, lambda: copy.deepcopy(self.inputs), self.report['steps'],
                            load_pipeline_config(), self.report['pipeline_run_id'], self.report['integrity_summary'], at=kwargs.pop('at', AT), **kwargs)

    def view(self, **kwargs):
        return e.read_view(self.db, at=kwargs.pop('at', AT), **kwargs)

    def test_daily_bar_date_precision_is_valid_for_daily_use(self):
        source = daily()
        value = t.evaluate(source, '2026-09-08T20:05:00+09:00', calendar())
        self.assertEqual(value['state'], 'fresh')
        self.assertEqual(source['provider_value'], '2026-09-08')
        self.assertEqual(source['precision'], 'date')
        self.assertIsNone(source['fetched_at'])
        self.assertFalse(value['recommendation_authority'])

    def test_daily_bar_does_not_become_realtime_quote(self):
        value = t.evaluate(daily(), '2026-09-09T10:00:00+09:00', calendar(), intended_use='intraday_quote')
        self.assertEqual(value['required_session'], '2026-09-08')
        self.assertEqual(value['reason'], 'daily_context_not_intraday_quote')
        self.assertNotEqual(value['state'], 'fresh')

    def test_weekend_and_synthetic_holiday_follow_explicit_calendar(self):
        value = t.evaluate(daily('2026-09-11'), '2026-09-14T20:00:00+09:00', calendar(('2026-09-10', '2026-09-11'), version='fictional-holiday-v1'))
        self.assertEqual(value['state'], 'fresh')
        self.assertEqual(value['required_session'], '2026-09-11')
        self.assertFalse(e.temporal_policy().get('calendars'))  # Editorial article policy is not a trading calendar.
        self.assertEqual(e.temporal_policy()['contracts']['article']['max_age_seconds'],86400)

    def test_us_session_is_not_korean_local_date(self):
        c = calendar(('2026-09-08',), 'US')
        c['sessions'][0].update(open_utc='2026-09-08T13:30:00Z', close_utc='2026-09-08T20:00:00Z')
        value = t.evaluate(daily(market='US'), '2026-09-09T06:00:00+09:00', c)
        self.assertEqual(value['state'], 'fresh')
        self.assertEqual(value['source_value'], '2026-09-08')

    def test_session_close_handles_dst_and_short_session_metadata(self):
        c = calendar(('2026-03-06', '2026-03-09', '2026-03-10'), 'US')
        for row, close in zip(c['sessions'], ('21:00', '20:00', '17:00')):
            row.update(open_utc=row['session']+'T14:00:00Z', close_utc=row['session']+'T'+close+':00Z')
        for at, day in [('2026-03-09T19:30:00Z','2026-03-06'), ('2026-03-09T20:30:00Z','2026-03-09'), ('2026-03-10T17:30:00Z','2026-03-10')]:
            self.assertEqual(t.completed_session(c, 'US', at)[0]['session'], day)
        self.assertNotEqual(t.evaluate(daily('2026-03-09','US'), '2026-03-09T19:30:00Z', c)['state'], 'fresh')

    def test_missing_calendar_or_market_stays_unknown(self):
        for market in (None, 'KR'):
            result = t.evaluate(daily(market=market), AT)
            self.assertEqual(result['state'], 'unknown_time')
            self.assertEqual(result['precision'], 'date')
            self.assertIn(result['reason'], ('market_missing', 'calendar_evidence_missing'))
        c = calendar()
        c['market'] = 'US'
        self.assertEqual(t.evaluate(daily(), AT, c)['reason'], 'calendar_market_conflict')

    def test_new_collection_does_not_refresh_old_source(self):
        source = dict(daily('2026-09-04'), fetched_at='2026-09-08T20:04:00+09:00')
        result = t.evaluate(source, '2026-09-08T20:05:00+09:00', calendar())
        self.assertEqual(result['state'], 'stale')
        self.assertEqual(result['source_value'], '2026-09-04')
        self.assertIsNone(source['first_collected_at'])

    def test_intraday_source_time_is_required(self):
        policy = {'version':'fixture-v1','source_ref':'https://example.invalid/quote-contract','max_age_seconds':300}
        for value, expected in [('2026-09-08','unknown_time'), ('2026-09-08T09:00:00+09:00','stale')]:
            source = t.contract({'market':'KR','fetched_at':'2026-09-08T14:00:00+09:00'}, kind='intraday_price', value=value)
            self.assertEqual(t.evaluate(source, '2026-09-08T14:00:00+09:00', policy=policy)['state'], expected)
        self.inputs['gainers']['items'][0].pop('provider_timestamp')
        self.publish()
        obs = next(o for o in self.view()['status']['coverage']['gainers']['inputs']['gainers']['observations'] if o['entity']=='005930.KS')
        self.assertEqual(obs['current_validity']['reason'], 'precise_provider_time_missing')

    def test_future_or_conflicting_source_time_is_not_repaired_silently(self):
        s = t.contract({'market':'KR','fetched_at':'2026-09-08T14:00:00+09:00'}, kind='intraday_price', value='2026-09-09T14:00:00+09:00')
        self.assertEqual(t.evaluate(s,'2026-09-08T14:00:00+09:00')['state'],'future_time')
        s['provider_value'] = '2026-09-08T15:00:00+09:00'
        self.assertEqual(t.evaluate(s,'2026-09-08T16:00:00+09:00')['state'],'inconsistent')

    def test_old_article_remains_background_evidence(self):
        s = t.contract({'published_at':'2026-08-10T10:00:00Z','fetched_at':'2026-09-08T10:00:00Z','url':'https://example.invalid/old'}, kind='article', value='2026-08-10T10:00:00Z')
        result = t.evaluate(s, AT, policy={'version':'test-v1','source_ref':s['source_ref'],'max_age_seconds':7*86400})
        self.assertEqual(result['reason'],'background_only')
        self.assertEqual(result['cause_status'],'unproven')
        self.assertEqual(s['published_at'],'2026-08-10T10:00:00Z')

    def test_article_correction_preserves_original_version(self):
        self.publish()
        original = self.view()['snapshot']
        for name in ('issues','news'):
            self.inputs[name]['issues'][0]['sources'][0].update(modified_at='2026-09-08T12:05:00Z',content_hash='corrected',supersedes='original',title='정정')
        self.publish(at='2026-09-08T12:10:00Z')
        current = self.view(at='2026-09-08T12:10:00Z')['snapshot']
        self.assertEqual(current['sources'][0]['revision'],2)
        self.assertEqual(current['sources'][0]['supersedes'],'original')
        self.assertEqual(self.view(snapshot_id=original['id'])['snapshot']['sources'],original['sources'])
        oldrec = next(r for r in original['records'] if r['scope']=='recommendations')
        newrec = next(r for r in current['records'] if r['scope']=='recommendations')
        self.assertEqual(oldrec['original_rationale'],newrec['original_rationale'])

    def test_unchanged_input_reuses_analysis(self):
        self.publish()
        original = self.view()['snapshot']
        with patch.object(e,'build',side_effect=AssertionError('duplicate analysis')):
            receipt = self.publish(at='2026-09-08T12:01:00Z')['receipt']
        self.assertEqual(receipt['processing_state'],'checked_no_change')
        self.assertEqual(receipt['metrics']['model_calls'],0)
        self.assertEqual(len(self.view()['history']),1)
        self.assertEqual(self.view()['snapshot']['generated_at'],original['generated_at'])

    def test_unchanged_content_new_session_rechecks_freshness(self):
        row = self.inputs['recommendations']['items'][0]
        row.update(source_kind='daily_bar',analysis_price_date='2026-09-08')
        policy={'calendars':{'KR':calendar()}}
        first=self.publish(policy=policy)['receipt']
        self.assertTrue(first['coverage']['recommendations']['current_usable'])
        with patch.object(e,'build',side_effect=AssertionError('not an analysis')):
            last=self.publish(at='2026-09-09T12:00:00Z',policy=policy)['receipt']
        self.assertEqual(last['snapshot_id'],first['snapshot_id'])
        self.assertFalse(last['coverage']['recommendations']['current_usable'])
        self.assertEqual(last['coverage']['recommendations']['inputs']['recommendations']['observations'][0]['state'],'stale')
        self.assertEqual(len(self.view()['history']),1)

    def test_contract_or_calendar_change_invalidates_relevant_cached_decision(self):
        first=self.publish()['receipt']
        initial=self.view()['snapshot']
        policy={'contracts':{'intraday_price':{'version':'v2','source_ref':'https://example.invalid/strict','max_age_seconds':1}}}
        with patch.object(e,'build',side_effect=AssertionError('irrelevant detail duplication')):
            second=self.publish(at='2026-09-08T12:01:00Z',policy=policy)['receipt']
        self.assertNotEqual(first['validity_policy_hash'],second['validity_policy_hash'])
        self.assertEqual(first['snapshot_id'],second['snapshot_id'])
        self.assertFalse(self.view(at='2026-09-08T12:01:00Z',policy=policy)['scope_publications']['recommendations']['current_usable'])
        self.assertEqual(self.view(snapshot_id=initial['id'])['snapshot']['records'],initial['records'])
        self.assertEqual(t.evaluate(daily(),AT,calendar(version='v2'))['calendar_version'],'v2')

    def test_proven_optional_research_no_longer_delays_core_publication(self):
        events=['input','recommendation_and_required_gates']
        published=self.publish()
        events.append('publish')
        self.assertEqual(published['publication_state'],'published')
        events.append('historical_research_complete_at_simulated_120000ms')
        self.assertLess(events.index('publish'),len(events)-1)
        # Assert the real wiring, not merely this fixture's hand-written event order.
        source=(ROOT/'tools/agents/research_pipeline_agent.py').read_text()
        self.assertLess(source.index('steps.append(publish_daily_core('),source.index("add('research_hypothesis'"))
        self.assertGreater(source.index('steps.append(publish_daily_core('),source.index("add('paper_trader_integrity'"))
        self.assertIn("add('paper_fund_historical_replay'",source)

    def test_optional_label_does_not_override_actual_required_dependency(self):
        self.report['steps'].append({'agent':'labelled_optional_context','status':'failed_optional','produces':['synthetic-required-input']})
        self.report['steps'][0]['consumes']=['synthetic-required-input']
        receipt=self.publish()['receipt']
        self.assertEqual(receipt['publication_guard']['state'],'blocked')
        self.assertTrue(receipt['publication_guard']['required_consumer_failures'])
        self.assertNotIn('recommendations',self.view()['scope_publications'])

    def test_post_publication_research_failure_preserves_published_result(self):
        self.publish()
        original=self.view()['scope_publications']['recommendations']
        self.report['steps'].append({'agent':'research_hypothesis','status':'failed_optional','returncode':124})
        from tools.agents.lib.pipeline_state import build_pipeline_state
        state=build_pipeline_state(self.report)
        self.assertEqual(state['result']['state'],'partial')
        self.assertEqual(self.view()['scope_publications']['recommendations'],original)

    def test_required_gate_failure_preserves_previous_valid_generation(self):
        self.publish()
        original=self.view()['scope_publications']['recommendations']
        self.inputs['recommendations']['items'][0]['analysis_price']=90000
        self.report['steps'][0].update(status='failed_required',returncode=1)
        attempt=self.publish(at='2026-09-08T12:01:00Z')['receipt']
        view=self.view(at='2026-09-08T12:01:00Z')
        self.assertEqual(view['scope_publications']['recommendations']['snapshot_id'],original['snapshot_id'])
        self.assertTrue(view['scope_publications']['recommendations']['retained_from_previous_attempt'])
        self.assertIn('required_gates_blocked',attempt['publication_guard']['reason'])

    def test_normal_zero_recommendations_differs_from_failure_empty_array(self):
        self.publish()
        self.inputs['recommendations']['items']=[]
        self.inputs['recommendations']['status']='ok'
        zero=self.publish(at='2026-09-08T12:01:00Z')['receipt']
        self.assertEqual(zero['coverage']['recommendations']['state'],'empty')
        view=self.view(at='2026-09-08T12:01:00Z')
        self.assertEqual([r for r in view['scope_snapshots']['recommendations']['records'] if r['scope']=='recommendations'],[])
        self.inputs['recommendations']['status']='failed'
        self.publish(at='2026-09-08T12:02:00Z')
        self.assertEqual(self.view()['scope_publications']['recommendations']['snapshot_id'],zero['snapshot_id'])
        self.db=Path(self.tmp.name)/'empty.sqlite3'
        self.publish()
        self.assertNotIn('recommendations',self.view()['scope_publications'])

    def test_partial_scopes_keep_their_actual_generation_and_source_time(self):
        self.publish()
        original=self.view()['scope_publications']['recommendations']
        self.inputs['recommendations']['status']='failed'
        self.inputs['gainers']['items'][0]['volume']=3000000
        attempt=self.publish(at='2026-09-08T12:01:00Z')['receipt']
        view=self.view(at='2026-09-08T12:01:00Z')
        self.assertFalse(view['status']['current_usable'])
        self.assertEqual(view['scope_publications']['recommendations']['published_at'],original['published_at'])
        self.assertEqual(view['scope_publications']['gainers']['snapshot_id'],attempt['snapshot_id'])
        g=next(r for r in view['scope_snapshots']['gainers']['records'] if r['scope']=='gainers')
        self.assertFalse(g['trade_eligible'])
        self.assertEqual(g['source_time']['provider_value'],AT)

    def test_interrupted_publication_is_atomic_and_retry_is_idempotent(self):
        self.publish()
        original=self.view()['scope_publications']
        with sqlite3.connect(self.db) as conn:
            original_pointers=conn.execute('SELECT * FROM scope_publications ORDER BY scope').fetchall()
        self.inputs['gainers']['items'][0]['volume']=3000000
        def fault(conn):
            self.assertEqual(self.view()['scope_publications'],original)
            raise RuntimeError('synthetic pointer commit fault')
        self.assertEqual(self.publish(before_commit=fault)['receipt']['state'],'failed')
        retained=self.view()['scope_publications']
        for name, meta in original.items():
            self.assertTrue(retained[name]['retained_from_previous_attempt'])
            self.assertEqual({k:v for k,v in retained[name].items() if k not in ('retained_from_previous_attempt','reused_in_current_attempt')},
                             {k:v for k,v in meta.items() if k not in ('retained_from_previous_attempt','reused_in_current_attempt')})
        with sqlite3.connect(self.db) as conn:
            self.assertEqual(conn.execute('SELECT * FROM scope_publications ORDER BY scope').fetchall(),original_pointers)
        self.assertEqual(len(self.view()['history']),1)
        self.publish()
        count=len(self.view()['history'])
        self.publish()
        self.assertEqual(len(self.view()['history']),count)
        with sqlite3.connect(self.db) as c:
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')

    def test_overlapping_attempts_preserve_writer_ownership_and_newer_valid_result(self):
        e.connect(self.db).close()
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(lambda _:self.publish(),range(6)))
        self.assertEqual(len(self.view()['history']),1)
        self.inputs['gainers']['items'][0]['volume']=3000000
        newer=self.publish(at='2026-09-08T12:02:00Z')['receipt']
        self.inputs['gainers']['items'][0]['volume']=1
        self.assertEqual(self.publish(at='2026-09-08T12:01:00Z')['receipt']['state'],'superseded')
        self.assertEqual(self.view()['scope_publications']['gainers']['snapshot_id'],newer['snapshot_id'])
        from tools.agents.research_pipeline_agent import runtime_writer_audit
        audit=runtime_writer_audit('test',{'writes':[],'enforce_writes':True},[],{}, {'/tmp/opendart_financials_latest.json':{'mtime_ns':2,'size':1}})
        self.assertGreater(audit['unexpected_count'],0)

    def test_fixed_input_decisions_auth_and_phase1_state_contracts_are_preserved(self):
        before=copy.deepcopy(self.inputs)
        self.publish()
        self.assertEqual(self.inputs,before)
        record=next(r for r in self.view()['snapshot']['records'] if r['scope']=='recommendations')
        self.assertEqual(record['action'],before['recommendations']['items'][0]['action'])
        self.assertFalse(record['trade_eligible'])
        from test_status_lifecycle import APITests
        APITests('test_http_auth_root_path_and_status_views_with_synthetic_inputs').test_http_auth_root_path_and_status_views_with_synthetic_inputs()
        APITests('test_recommendation_unknown_and_confirmed_zero_contract').test_recommendation_unknown_and_confirmed_zero_contract()

    def test_resource_measurement_and_natural_run_claims_are_evidence_scoped(self):
        path=ROOT.parent/'artifacts/resource-comparison.json'
        data=json.loads(path.read_text())
        self.assertFalse(data['production_observed'])
        for name in ('before','after'):
            for key in ('start_to_core_publish_ms','total_run_ms','stage_durations','reused_detail_count','additional_model_calls','additional_model_tokens','inserted_rows','stored_byte_delta'):
                self.assertIn(key,data[name])
            self.assertEqual(data[name]['additional_model_calls'],0)
        self.assertEqual(data['before']['input_hash'],data['after']['input_hash'])
        self.assertIn('synthetic',data['measurement_kind'])


if __name__=='__main__':
    unittest.main()
