"""Run once per new output folder; no browser, external IO, installation or production."""
import datetime,json,os,pathlib,subprocess,sys,time
a=pathlib.Path(__file__).resolve().parent;w=a.parents[1];r=w/'paper-trader'
out=a/sys.argv[1];out.mkdir(exist_ok=False)
node=os.environ.get('PT_NODE','node');env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
results=[]
def run(name,args,extra=None):
    start=time.monotonic()
    result=subprocess.run(args,cwd=r,env=dict(env,**(extra or {})),text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (out/(name+'.log')).write_text(result.stdout)
    results.append(dict(name=name,command=args,exit_code=result.returncode,seconds=round(time.monotonic()-start,3),log=str((out/(name+'.log')).relative_to(w))))
    (out/'results.json').write_text(json.dumps(results,indent=2)+'\n')
    if result.returncode:raise SystemExit(name+' failed; see '+str(out))
run('before',[sys.executable,'-B',str(a/'probe.py'),str(a/'baseline/source'),str(out/'before')])
run('after',[sys.executable,'-B',str(a/'probe.py'),str(r),str(out/'after')])
before=json.loads((out/'before.log').read_text());after=json.loads((out/'after.log').read_text())
assert not before['explicit_price_present'] and after['explicit_price_present']
assert before['record']=={k:v for k,v in after['record'].items() if k!='price_reference'}
(out/'preserved-record.json').write_text(json.dumps({'all_prior_recommendation_fields_equal':True,'source_price':before['technical_last'],'published_price':after['record']['price_reference']['analysis_price'],'target_stop':'unavailable; no compatible strategy formula'},indent=2)+'\n')
run('python-contracts',[sys.executable,'-B','-m','unittest','-v',
    'tests_terminal.test_price_reference','tests_terminal.test_prices','tests_terminal.test_provider_throttle',
    'tests_terminal.test_boundaries',
    'tests_terminal.test_autonomy.Autonomy.test_missing_delay_eod_positive_intraday_rejected_and_original_times',
    'tests_terminal.test_autonomy.Autonomy.test_stale_out_of_range_collection_contradiction_and_hash_forgery',
    'tests_terminal.test_product.Product.test_http_auth_assets_root_path_and_pure_get',
    'tests_terminal.test_product.Product.test_paper_observe_rejects_unpublished_decision_even_if_claimed_eligible'])
run('build-fixture',[sys.executable,'-B','-m','tests_terminal.build_price_reference_fixture',str(out/'generated')])
run('aggregate-fixture',[node,'tests_terminal/ui_recommendations_fixture.mjs',str(out/'generated'),str(out/'ui')])
run('node-renderer-app',[node,'--test','tests_terminal/test_ui.mjs','tests_terminal/test_recommendations_ui.mjs',
    'tests_terminal/test_recommendations_app.mjs','tests_terminal/test_price_reference_ui.mjs'],{'PT_TERMINAL_FIXTURE':str(out/'ui'),'PT_RECOMMENDATIONS_FIXTURE':str(out/'ui')})
run('browser-syntax',[node,'--check','tests_terminal/browser.mjs'])
print(json.dumps({'status':'passed','results':results,'browser':'not run: known worker SIGABRT; operator required'},indent=2))
