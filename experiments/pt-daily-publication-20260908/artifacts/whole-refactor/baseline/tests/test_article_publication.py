"""Default application policy -> real producer mirrors -> core/CLI -> subset API."""
import copy
import io
import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from tools.agents.lib import investment_evidence as e, core_publication as core, runtime
from tools.agents import investment_evidence_agent as cli, market_news_issue_scout_agent as scout
from tools.agents.lib.stage_manifest import load_pipeline_config
from test_investment_evidence import sample_inputs, AT

ROOT=Path(__file__).resolve().parents[1]

def article(key='fresh',published='2026-09-08T10:00:00Z'):
    return {'issue_id':'article-'+key,'type':'news_first_market_issue','label':key,
            'mentioned_symbols':['SYNTH'],'expected_impact':'positive','narrative':'미검증 가격 777.77% 상승 가설',
            'sources':[{'source_id':key,'url':'https://example.invalid/'+key,'title':key+' 기업 발표',
                        'published_at':published,'fetched_at':AT}],
            'price_confirmation':{'avg_1d_return_pct':777.77,'as_of':None}}

class ArticlePublicationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.db=self.root/'evidence.sqlite3'
        self.inputs=sample_inputs()
        self.inputs['issues']={'run_at':AT,'status':'ok','issues':[]}
        self.inputs['news']={'run_at':AT,'status':'ok','issues':[article()]}
        self.inputs['recommendations']['items'][0]['trade_eligible']=True
        self.inputs['gainers']['items'][0].pop('provider_timestamp')

    def publish(self, at=AT, **kwargs):
        return core.publish(self.db,lambda:copy.deepcopy(self.inputs),[],load_pipeline_config(),'synthetic-article-cycle',{'status':'failed','problem_count':6},at=at,**kwargs)

    def view(self, **kwargs): return e.read_view(self.db,at=kwargs.pop('at',AT),**kwargs)

    def test_default_config_actual_producer_mirrors_core_cli_and_query(self):
        configured=load_pipeline_config()['evidence_temporal']
        self.assertEqual(e.temporal_policy(),configured)
        self.assertEqual(configured['contracts']['article']['max_age_seconds'],86400)
        self.assertFalse(configured.get('calendars'))
        self.inputs['news']['issues'][0]['sources'][0]['published_at']=scout.parse_pub_date('Tue, 08 Sep 2026 10:00:00 +0000')
        with patch('app.database.save_latest_artifact'),patch.object(runtime,'ROOT',self.root):
            for scope,(name,_) in e.INPUTS.items(): runtime.write_json_and_static(self.root/(name+'.json'),self.inputs[scope])
        load=lambda:e.read_inputs(self.root/'absent-source.sqlite3',self.root/'state/latest')
        receipt=core.publish(self.db,load,[],load_pipeline_config(),'synthetic-article-cycle',{'status':'failed','problem_count':6},at=AT)
        self.assertEqual(receipt['semantic_status'],'partial')
        self.assertEqual(receipt['receipt']['validity_policy'],configured)
        view=self.view(scope='issues');p=view['scope_publications']['issues']
        self.assertEqual(p['article_publication']['eligible_count'],1)
        self.assertTrue(p['current_usable']);self.assertEqual(p['run_id'],'synthetic-article-cycle')
        self.assertFalse(p['retained_from_previous_attempt'])
        self.assertTrue(p['current_validity']['current_usable'])
        self.assertFalse(p['current_validity']['input_current_usable'])
        self.assertEqual(len(view['snapshot']['records']),1)
        self.assertNotIn('recommendations',view['scope_publications']);self.assertNotIn('gainers',view['scope_publications'])
        with patch('sys.argv',['evidence','--source-db',str(self.root/'absent-source.sqlite3'),'--mirrors',str(self.root/'state/latest'),'--store',str(self.db)]),patch.object(e,'now',return_value=AT),redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(),1)  # real CLI preserves whole-attempt partial
        self.assertEqual(json.loads(out.getvalue())['validity_policy'],configured)
        self.assertEqual(self.view()['scope_publications']['issues']['published_at'],p['published_at'])

    def test_article_price_facts_are_separate_and_valid_price_can_show(self):
        self.publish();r=self.view(scope='issues')['snapshot']['records'][0]
        self.assertFalse(r['article_publication']['price_verified'])
        self.assertNotIn('777.77',json.dumps([r['facts'],r['reconsideration'],r['opposing_evidence'],r['interpretation']]))
        self.assertIsNone(r['avg_1d_return_pct'])
        self.assertIn('777.77',json.dumps(r['unverified_price_evidence']))
        self.inputs['news']['issues'][0]['price_confirmation'].update(as_of=AT,market='US',source_kind='intraday_price',validity_contract={'version':'synthetic-price-v1','source_ref':'https://example.invalid/price','max_age_seconds':60})
        self.publish();r=self.view(scope='issues')['snapshot']['records'][0]
        self.assertTrue(r['article_publication']['price_verified'])
        self.assertEqual(r['avg_1d_return_pct'],777.77)
        expired=self.view(scope='issues',at='2026-09-08T12:02:00Z')['snapshot']['records'][0]
        self.assertIsNone(expired['avg_1d_return_pct'])
        prior=self.view()['scope_publications']['issues']['snapshot_id']
        self.inputs['news']['issues'][0]['price_confirmation']['validity_contract']['max_age_seconds']=0
        self.publish(at='2026-09-08T12:00:01Z')
        view=self.view(scope='issues',at='2026-09-08T12:00:01Z')
        self.assertEqual(view['scope_publications']['issues']['snapshot_id'],prior)
        self.assertFalse(view['snapshot']['records'][0]['article_publication']['price_verified'])

    def test_mixed_subset_all_used_articles_must_pass_and_partial_history_retains_exclusions(self):
        mixed=article('mixed');mixed['sources']+=article('old-in-mixed','2026-09-01T10:00:00Z')['sources']
        prices=article('price-only');prices['sources']=[]
        rows=[article(),article('unknown',None),article('old','2026-09-01T10:00:00Z'),article('future','2026-09-09T10:00:00Z'),article('naive','2026-09-08T10:00:00'),prices,mixed]
        self.inputs['news']['issues']=rows
        receipt=self.publish()['receipt'];view=self.view(scope='issues')
        selected=view['scope_publications']['issues']['article_publication']
        self.assertEqual((selected['eligible_count'],selected['excluded_count']),(1,6))
        self.assertEqual(len(view['snapshot']['records']),1)
        history=self.view(scope='issues',snapshot_id=receipt['snapshot_id'])
        self.assertEqual(len(history['snapshot']['records']),7)
        self.assertEqual(view['status']['state'],'partial')
        self.assertEqual({r['id'] for r in view['snapshot']['records']},set(selected['selected_record_ids']))
        self.assertEqual(len([r for r in self.view()['snapshot']['records'] if r['scope']=='issues']),1)

    def test_all_excluded_is_not_confirmed_zero_and_zero_replaces_previous(self):
        self.inputs['news']['issues']=[article('bad',None)]
        self.publish();self.assertNotIn('issues',self.view()['scope_publications'])
        self.assertFalse(self.view()['status']['coverage']['issues']['article_publication']['confirmed_empty'])
        self.inputs['news']['issues']=[article()];self.publish()
        self.inputs['news']['issues']=[];self.publish()
        p=self.view(scope='issues')['scope_publications']['issues']
        self.assertTrue(p['article_publication']['confirmed_empty']);self.assertTrue(p['current_usable'])
        self.assertEqual(self.view(scope='issues')['snapshot']['records'],[])

    def test_expiry_rechecks_without_mutation_and_failed_attempt_retains_last_good(self):
        initial=self.publish()['receipt'];p=self.view()['scope_publications']['issues']
        with sqlite3.connect(self.db) as db: before=db.execute('SELECT * FROM snapshots').fetchall()
        end=self.view(scope='issues',at='2026-09-09T10:00:01Z')
        self.assertFalse(end['scope_publications']['issues']['current_usable'])
        self.assertEqual(end['snapshot']['records'],[])
        with sqlite3.connect(self.db) as db: self.assertEqual(before,db.execute('SELECT * FROM snapshots').fetchall())
        self.publish();self.assertEqual(self.view()['scope_publications']['issues']['published_at'],p['published_at'])
        def fail(_):raise OSError('synthetic pointer failure')
        self.inputs['news']['issues'].append(article('second'))
        self.assertEqual(self.publish(before_commit=fail)['receipt']['state'],'failed')
        view=self.view(scope='issues');self.assertEqual(len(view['snapshot']['records']),1)
        self.assertEqual(view['scope_publications']['issues']['snapshot_id'],initial['snapshot_id'])

    def test_unknown_or_malformed_policy_and_source_conflicts_do_not_admit(self):
        for contents in ('[]','null','{"evidence_temporal": []}','invalid json'):
            with patch.object(e.Path,'read_text',return_value=contents):
                self.assertEqual(e.temporal_policy(),{})
        for policy in ({},{'contracts':[]},{'contracts':{'article':None}},{'contracts':{'article':{'version':2,'source_ref':'x','max_age_seconds':86400}}}):
            receipt=self.publish(policy=policy)['receipt']
            self.assertNotEqual(receipt['state'],'failed')
            self.assertFalse(receipt['coverage']['issues']['article_publication']['current_usable'])
        self.inputs['issues']['issues']=[copy.deepcopy(self.inputs['news']['issues'][0])]
        self.inputs['issues']['issues'][0]['sources'][0]['title']='conflicting title'
        self.assertFalse(self.publish()['receipt']['coverage']['issues']['article_publication']['current_usable'])

    def test_exact_24h_and_missing_other_producer(self):
        self.inputs['issues']=None
        self.inputs['news']['issues'][0]['sources'][0]['published_at']='2026-09-07T12:00:00Z'
        self.publish()
        self.assertTrue(self.view()['scope_publications']['issues']['current_usable'])
        self.assertFalse(self.view(at='2026-09-08T12:00:01Z')['scope_publications']['issues']['current_usable'])

    def test_unknown_policy_holds_even_an_observed_empty_input(self):
        self.inputs['news']['issues']=[]
        receipt=self.publish(policy={})['receipt']
        selected=receipt['coverage']['issues']['article_publication']
        self.assertTrue(selected['confirmed_empty'])  # observed zero is retained, publication still held
        self.assertFalse(selected['current_usable'])
        self.assertIn('provider_age_contract_missing',selected['exclusion_reasons'])
        self.assertNotIn('issues',self.view()['scope_publications'])
        self.publish()
        view=self.view(policy={})
        self.assertFalse(view['scope_publications']['issues']['current_usable'])

if __name__=='__main__':unittest.main()
