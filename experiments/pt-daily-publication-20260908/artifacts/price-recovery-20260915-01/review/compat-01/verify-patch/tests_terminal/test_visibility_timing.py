import copy,json,unittest
from pathlib import Path
from terminal import acquisition,service,query,publication
from terminal.producer import produce
from tests_terminal.test_research_price_plan import input_fixture
from tests_terminal.test_autonomy import loader,NOW
from tests_terminal.support import temporary

class VisibilityTiming(unittest.TestCase):
    def setUp(self):
        temp=temporary();self.addCleanup(temp.cleanup);root=Path(temp.name)
        self.a,self.r=root/'a.db',root/'r.db';self.policy,manifest,response=input_fixture()
        service.initialize(self.a,self.r,self.policy)
        bundle=acquisition.collect(self.a,manifest,'visibility-run',policy=self.policy,calendar_loader=loader,clock=lambda:NOW,fetcher=lambda *_:{'status':200,'body':json.dumps(response).encode()})
        service.cycle(self.a,self.r,produce(bundle),policy=self.policy,as_of=NOW,isolated=True)
        self.at='2026-09-09T08:12:00+00:00'
        self.receipt={'schema':'pt.terminal.jobs.v1','execution_id':'synthetic-execution','pipeline_run_id':'visibility-run','execution_started':True,'cleanup_verified':True,'lock_released':True,'state':'partial','semantic_status':'partial','process_returncode':0,'completed_at':'2026-09-09T08:11:00+00:00'}
    def group(self):return query.scope(self.r,'recommendations',self.at)
    def test_real_producer_query_cannot_use_collection_completion_as_execution_completion(self):
        before=self.group();self.assertEqual(before['last_attempt']['run_completed_at'],NOW)
        self.assertEqual(before['attempt_completion'],{'state':'unknown','completed_at':None})
        publication.publish_document(self.r,'operations','last_attempt',self.receipt)
        db_before=[self.a.read_bytes(),self.r.read_bytes()];after=self.group()
        self.assertEqual(after['attempt_completion']['completed_at'],self.receipt['completed_at'])
        self.assertEqual(before['last_attempt'],after['last_attempt']);self.assertEqual(before['current'],after['current']);self.assertEqual(before['records'],after['records'])
        self.assertEqual(db_before,[self.a.read_bytes(),self.r.read_bytes()])
    def test_wrong_run_unverified_cleanup_future_precommit_or_undated_receipt_stays_unknown(self):
        cases=[{'pipeline_run_id':'other-run'},{'cleanup_verified':False},{'lock_released':False},{'execution_started':False},{'state':'running'},
               {'completed_at':'2026-09-09T08:13:00+00:00'},{'completed_at':'2026-09-09T08:09:00+00:00'},{'completed_at':'2026-09-09T08:11:00'},{'schema':'unverified'}]
        for change in cases:
            with self.subTest(change=change):
                operation=copy.deepcopy(self.receipt);operation.update(change)
                publication.publish_document(self.r,'operations','last_attempt',operation)
                self.assertIsNone(self.group()['attempt_completion']['completed_at'])
    def test_all_scopes_share_only_matching_execution_completion_without_rewriting_domain_outcomes(self):
        before=query.overview(self.r,self.at)
        operation=dict(self.receipt,state='failed',semantic_status='failed',process_returncode=0)
        publication.publish_document(self.r,'operations','last_attempt',operation)
        after=query.overview(self.r,self.at)
        for scope,g in after['scopes'].items():
            self.assertEqual(g['attempt_completion']['completed_at'],operation['completed_at'])
            self.assertEqual(g['last_attempt']['outcome'],before['scopes'][scope]['last_attempt']['outcome'])
            self.assertEqual(g['current'],before['scopes'][scope]['current'])

if __name__=='__main__':unittest.main()
