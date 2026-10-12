"""Additional edge regressions for immutable scope identities and policy changes."""
import copy
import sqlite3
import unittest
from unittest.mock import patch
from test_daily_publication import DailyPublicationTests, calendar, daily
from tools.agents.lib import investment_evidence as e, source_time as t


class EdgeTests(unittest.TestCase):
    def setUp(self):
        self.fixture=DailyPublicationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def test_other_scope_change_preserves_recommendation_publication_time(self):
        f=self.fixture
        f.publish()
        before=f.view()['scope_publications']['recommendations']
        f.inputs['gainers']['items'][0]['volume']=8000000
        f.publish(at='2026-09-08T12:01:00Z')
        after=f.view(at='2026-09-08T12:01:00Z')['scope_publications']['recommendations']
        for key in ('snapshot_id','content_id','published_at','analysis_generated_at','run_id','input_provenance'):
            self.assertEqual(before[key],after[key])
        self.assertTrue(after['reused_in_current_attempt'])
        self.assertFalse(after['retained_from_previous_attempt'])

    def test_provider_collection_and_wrapper_recheck_do_not_reanalyze(self):
        f=self.fixture
        f.publish()
        f.inputs['gainers']['run_at']='2026-09-08T12:01:00Z'
        f.inputs['gainers']['items'][0]['captured_at']='2026-09-08T12:01:00Z'
        with patch.object(e,'build',side_effect=AssertionError('collection is not analysis')):
            receipt=f.publish(at='2026-09-08T12:01:00Z')['receipt']
        self.assertEqual(receipt['processing_state'],'checked_no_change')
        self.assertEqual(len(f.view()['history']),1)

    def test_empty_without_success_contract_and_failed_guard_never_zero(self):
        f=self.fixture
        f.inputs['recommendations']['items']=[]
        self.assertFalse(f.publish()['receipt']['coverage']['recommendations']['current_usable'])
        self.assertNotIn('recommendations',f.view()['scope_publications'])

    def test_calendar_coverage_timezone_and_session_conflicts_fail_closed(self):
        for update,reason in [({'coverage_end':'2026-09-07T00:00:00Z'},'calendar_coverage_unknown'),
                              ({'exchange_timezone':'invalid/zone'},'calendar_timezone_unknown'),
                              ({'sessions':[{}]},'calendar_session_conflict')]:
            c=calendar();c.update(update)
            self.assertEqual(t.evaluate(daily(),'2026-09-08T12:00:00Z',c)['reason'],reason)
        self.assertEqual(t.evaluate(dict(daily(),trading_date='2026-09-07'),'2026-09-08T12:00:00Z',calendar())['reason'],'provider_trading_date_conflict')

    def test_current_policy_recheck_never_rewrites_stored_details(self):
        f=self.fixture
        f.publish()
        with sqlite3.connect(f.db) as conn:
            before=conn.execute('SELECT * FROM snapshots').fetchall(),conn.execute('SELECT * FROM revisions').fetchall()
        policy={'contracts':{'intraday_price':{'version':'strict-v2','source_ref':'https://example.invalid/strict','max_age_seconds':0}}}
        view=f.view(at='2026-09-08T12:01:00Z',policy=policy)
        self.assertFalse(view['scope_publications']['recommendations']['current_usable'])
        with sqlite3.connect(f.db) as conn:
            self.assertEqual(before,(conn.execute('SELECT * FROM snapshots').fetchall(),conn.execute('SELECT * FROM revisions').fetchall()))

    def test_unverified_eligible_record_does_not_escape_through_gainer_packet(self):
        f=self.fixture
        f.inputs['recommendations']['items'][0]['trade_eligible']=True
        f.report['steps'][0]['status']='failed_required'
        f.publish()
        view=f.view(scope='gainers')
        self.assertNotIn('recommendations',view['scope_publications'])
        self.assertTrue(all(r['scope']=='gainers' and not r['trade_eligible'] for r in view['snapshot']['records']))


if __name__=='__main__':
    unittest.main()
