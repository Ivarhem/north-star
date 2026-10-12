"""Synthetic bounded cycle measurements; run from paper-trader with PYTHONPATH=."""
import copy,json,platform,sqlite3,sys,time
from pathlib import Path
from contextlib import closing
from datetime import datetime,timezone
from terminal import acquisition,service,query
from terminal.producer import produce
from terminal.domain import identity
from tests_terminal.test_autonomy import setup_policy,loader,response_at,NOW,NEXT


def main(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    a,r=folder/'analysis.db',folder/'read.db';policy,manifest,response=setup_policy()
    service.initialize(a,r,policy);steps=[];calls=[]
    def sizes():
        return {p.name:p.stat().st_size for p in folder.iterdir() if p.is_file()}
    def counts():
        out={}
        for db_path,tables in [(a,['raw_sources','analyses','runs','candidates','calendar_evidence','auto_paper_decisions','auto_paper_prices','auto_paper_results','auto_paper_price_revisions','auto_paper_adjustments']), (r,['generations','records','performance'])]:
            with closing(sqlite3.connect(db_path.as_uri()+'?mode=ro',uri=True)) as db:
                for table in tables:out[table]=db.execute('SELECT count(*) FROM '+table).fetchone()[0]
        return out
    for label,now,run,data in [('first',NOW,'measure-first',response),('next',NEXT,'measure-next',response_at(response,10)),('retry',NEXT,'measure-next',response_at(response,10))]:
        inp=copy.deepcopy(manifest);inp['supplied_sources'][0].update(published_at=now,collected_at=now)
        def fetch(*_):calls.append(label);return {'status':200,'body':json.dumps(data).encode()}
        before=counts();started=time.perf_counter()
        bundle=acquisition.collect(a,inp,run,policy=policy,clock=lambda:now,calendar_loader=loader,fetcher=fetch)
        result=service.cycle(a,r,produce(bundle),policy=policy,as_of=now,isolated=True)
        elapsed=time.perf_counter()-started;after=counts()
        steps.append({'step':label,'elapsed_seconds':elapsed,'state':result['state'],'paper':result['paper_performance'],
                      'rows':after,'row_delta':{k:after[k]-before[k] for k in after},'bytes':sizes(),
                      'policy_hash':identity(policy),'calendar_evidence_hash':bundle['calendar_evidence']['evidence_hash'],
                      'reused_publication_receipts':sum(x['reused'] for x in result['receipts'])})
    assert all(v==0 for v in steps[-1]['row_delta'].values()),steps[-1]
    report={'recorded_at':datetime.now(timezone.utc).isoformat(),'python':sys.version,'platform':platform.platform(),
            'synthetic_only':True,'steps':steps,'mock_chart_responses':len(calls),'network_calls':0,'model_calls':0,
            'bounded_contract':{'per_cycle_pending_candidates':100,'reviewed_decisions':200,'projected_rows':100,'per_asset_price_lookup_rows':2},
            'peak_memory_bytes':None,'peak_memory_reason':'No isolated per-cycle RSS instrument; bounded queries tested, not an RSS claim',
            'real_32GiB_archive_measurement':None,'production_results':None,'baseline_comparison':'Previous candidate had no automatic EOD path; these are current synthetic/retry measurements only.'}
    (folder.parent/'resource-results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'status':'passed','retry_all_row_deltas_zero':True,'mock_calls':len(calls)}))

if __name__=='__main__':main(Path(sys.argv[1]).resolve())
