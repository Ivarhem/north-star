import hashlib,json,re,shutil
from datetime import datetime,timezone
from pathlib import Path
W=Path(__file__).resolve().parents[2];A=W/'artifacts/p1-paper-simulation';C=A/'final-candidate'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
now=datetime.now(timezone.utc).isoformat();manifest=json.loads((W/'P1_CHANGED_FILES.json').read_text())
current=json.loads((C/'source-manifest.json').read_text());assert all(sha(W/'paper-trader'/p)==h for p,h in current.items())
cases=[]
for log,count in [('affected-final.log',72),('projection-final.log',24)]:
    text=(A/log).read_text();assert f'Ran {count} tests' in text and text.rstrip().endswith('OK')
    names=re.findall(r'^(test_\w+) \(([^\n]+)\) \.\.\. ',text,re.M);assert len(names)==count
    cases.append({'log':log,'passed':count,'failed':0,'tests':[{'name':n,'path':p} for n,p in names]})
text=(A/'node-fixed.log').read_text();assert 'pass 7' in text and 'fail 0' in text
own=cases[1]['tests'];acceptance={f'S{i}':[x['name'] for x in own if x['name'].startswith(f'test_S{i}_')] for i in range(1,7)}
assert all(acceptance.values())
validation={'recorded_at':now,'status':'local_implementation_passed','prd_version':'0.1','requirements':[f'PT-{i:03}' for i in range(1,11)],
            'acceptance_cases':acceptance,'python':{'runtime':'3.14.7','runs':cases,'unique_contracts':72,'final_p1_contracts':24,'runs_overlap':True},
            'node':{'runtime':'24.15.0','passed':7,'failed':0,'log':'node-fixed.log','actual_renderer_html_count':5,'fixture_sha256':sha(A/'ui-fixed/paper-simulation.json')},
            'browser':{'worker_executed':False,'operator_instructions':'OPERATOR.md','limitation':'No sandbox bypass/install; actual permitted browser geometry remains operator QA'},
            'resource_results':json.loads((A/'resource-results.json').read_text()),'release_verification':json.loads((A/'release-verification.json').read_text()),
            'baseline_count':70,'candidate_count':len(current),'changed_count':len(manifest['application_files']),
            'candidate_manifest_sha256':manifest['candidate_manifest_sha256'],'source_bundle_sha256':manifest['source_bundle_sha256'],
            'preserved_initial_failure':'first-tests.log: test fixture indexed empty eligible records instead of eligible+excluded; corrected without weakening source validation',
            'unchanged_prior_contracts':['automatic-eod','batch execution','acquisition and provider cooldown','policy and research qualification','auth/archive/query','scheduler config'],
            'production_deployed':False,'schedules_changed':False,'actual_account_access':False,'real_orders':0,'market_or_model_calls':0,'p2_p3_started':False,
            'economic_success_verified':False,'limits':['synthetic one currency/asset only','fixed declared fill/cost assumptions','sampled drawdown only','external-flow-adjusted return not implemented','meaningful revisions hold rather than rewrite historical fills','operator Ubuntu/browser validation not performed by worker']}
(A/'validation-results.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2)+'\n')
links=[]
for relative in ('paper-trader/AGENTS.md','paper-trader/README.md','paper-trader/docs/PRD.md'):
    path=W/relative
    for link in re.findall(r'\]\(([^)]+)\)',path.read_text()):
        if '://' in link:continue
        target=(path.parent/link.split('#')[0]).resolve();assert target.is_file(),(relative,link)
        links.append({'from':relative,'to':link})
(A/'documentation-checks.json').write_text(json.dumps({'links_checked':len(links),'links':links,'prd_original_requirements_and_acceptance_unchanged':True},ensure_ascii=False,indent=2)+'\n')
checkpoint={'at':now,'completed':'P1-C','source_manifest':'final-candidate/source-manifest.json','source_manifest_sha256':sha(C/'source-manifest.json'),
            'validation':'validation-results.json','readonly_ui_and_api':True,'operator_browser_unverified':True,'production_deployed':False}
(A/'P1-C-checkpoint.json').write_text(json.dumps(checkpoint,indent=2)+'\n')
progress=json.loads((W/'P1_IMPLEMENTATION_PROGRESS.json').read_text())
progress.update(updated_at=now,phase='implementation_complete',completed_checkpoints=['P1-A','P1-B','P1-C'],
                last_code_change_at=datetime.fromtimestamp(max((W/'paper-trader'/p).stat().st_mtime for p in current if p.startswith(('terminal/','tests_terminal/'))),timezone.utc).isoformat(),
                current_one='P1 합성 격리 구현·검증·고정81개 인계 완료',next_one='operator 독립 검토; P2/P3는 별도 범위로 자동 착수하지 않음',
                blockers=[],test_results={'affected_python_passed':72,'final_p1_python_passed':24,'overlap':True,'renderer_node_passed':7},
                artifact_refs=['artifacts/p1-paper-simulation/P1-A-checkpoint.json','artifacts/p1-paper-simulation/P1-B-checkpoint.json','artifacts/p1-paper-simulation/P1-C-checkpoint.json','artifacts/p1-paper-simulation/validation-results.json','artifacts/p1-paper-simulation/final-candidate/source-manifest.json'],
                production_changes=False,production_deployed=False,p2_p3_started=False)
(W/'P1_IMPLEMENTATION_PROGRESS.json').write_text(json.dumps(progress,ensure_ascii=False,indent=2)+'\n')
refs=['paper-trader/docs/PRD.md','paper-trader/docs/paper-simulation.md','paper-trader/README.md','P1_IMPLEMENTATION_REPORT.md','P1_IMPLEMENTATION_PROGRESS.json','P1_CHANGED_FILES.json',
      'artifacts/p1-paper-simulation/validation-results.json','artifacts/p1-paper-simulation/release-verification.json','artifacts/p1-paper-simulation/OPERATOR.md',
      'artifacts/p1-paper-simulation/final-candidate/source-manifest.json','artifacts/p1-paper-simulation/final-candidate/patch.diff','artifacts/p1-paper-simulation/final-candidate/source.tar.gz']
assert all((W/p).is_file() for p in refs)
(W/'status.json').write_text(json.dumps({'phase':'implementation_complete','summary':'P1-A/B/C 합성 격리 구현·고정 인계 완료. 게시 판단→위험→모의 주문/부분체결→현금/포지션→비용 포함 평가·세 커밋 복구·readonly UI를 연결했다. 영향 Python72, 최종 P1 재검사24(중복), renderer7 통과. 고정81개/70개 기준 patch·rollback 검증, 원래 PT10개/S1–S6 보존. 기존 automatic-eod·운영/예약/계좌/실주문/외부호출 변경0. 실제 Ubuntu/브라우저·운영 효과/수익성 미검증, P2/P3 미착수.','artifact_refs':refs},ensure_ascii=False,indent=2)+'\n')
for name in ('validation-results.json','release-verification.json','documentation-checks.json'):shutil.copy2(A/name,C/name)
print('P1 A/B/C complete; documents, results, fixed candidate and status verified')
