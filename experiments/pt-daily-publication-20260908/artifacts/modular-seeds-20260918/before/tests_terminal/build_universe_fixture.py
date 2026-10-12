"""Generate fresh synthetic actual-product UI evidence; never imports real KIS credentials."""
import json,sys,time
from pathlib import Path
from terminal import service,acquisition,query
from terminal.producer import produce
from terminal.kis_transport import Client
from tests_terminal.support import temporary
from tests_terminal.universe_fixture import fixture,quote,fake_master,calendar,NOW
def build(output):
    output=Path(output).resolve();allowed=Path(__file__).resolve().parents[2]/'artifacts'
    if allowed.resolve() not in output.parents or output.exists():raise ValueError('new_workspace_artifact_folder_required')
    output.mkdir(parents=True);started=time.monotonic()
    packets={};details=[];metrics={}
    for state in ('current','zero','partial'):
        with temporary() as tmp:
            root=Path(tmp);p,m,docs,e=fixture(root,budget=2 if state=='partial' else 40)
            a,r=root/'a.db',root/'r.db';service.initialize(a,r,p);calls=[]
            def collect(run,at=NOW,limited=False):
                def send(method,url,*_):
                    if method!='GET':raise AssertionError('token POST forbidden')
                    calls.append(url)
                    return {'status':429,'retry_after':'3600'} if limited else {'status':200,'body':quote(url,flat=state=='zero')}
                c=Client(env=e,sender=send,clock=lambda:at,sleeper=lambda _:None)
                return acquisition.collect(a,m,run,policy=p,clock=lambda:at,calendar_loader=calendar,kis_client=c,master_fetcher=fake_master(docs))
            b=collect(state);service.cycle(a,r,produce(b),policy=p,as_of=NOW,isolated=True)
            packets[state]=query.overview(r,NOW)
            metrics[state]={'quote_gets':len(calls),'analysis_bytes':a.stat().st_size,'read_bytes':r.stat().st_size,
                            'recommendation_records':len(packets[state]['scopes']['recommendations']['records'])}
            if state=='current':
                details=[query.evidence(r,row['record_id'],NOW) for row in packets[state]['scopes']['recommendations']['records']]
                at='2026-09-16T22:00:00+00:00';failed=collect('failed',at,True)
                service.cycle(a,r,produce(failed),policy=p,as_of=at,isolated=True)
                packets['failed_last_good']=query.overview(r,at)
    result=dict(packets,synthetic=True,details=details,overview=packets['current'],evidence={r['record_id']:r for r in details},performance={'items':[]},operations={'items':[]})
    (output/'fixture.json').write_text(json.dumps(result,ensure_ascii=False))
    metrics['elapsed_seconds']=time.monotonic()-started;metrics['external_calls']=0
    (output/'resources.json').write_text(json.dumps(metrics,indent=2))
    print(json.dumps({'output':str(output),'synthetic':True,'metrics':metrics},indent=2))
if __name__=='__main__':build(sys.argv[1])

