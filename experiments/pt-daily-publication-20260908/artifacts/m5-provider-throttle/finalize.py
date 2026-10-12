import hashlib,json,re,shutil
from datetime import datetime,timezone
from pathlib import Path
W=Path(__file__).resolve().parents[2];A=W/'artifacts/m5-provider-throttle';C=A/'final-candidate'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
now=datetime.now(timezone.utc).isoformat()
manifest=json.loads((W/'M5_PROVIDER_THROTTLE_CHANGED_FILES.json').read_text())
tests=[]
for log,count in [('python-recovery.log',49),('http-recovery.log',1)]:
    text=(A/log).read_text();assert f'Ran {count} tests' in text or f'Ran {count} test ' in text
    assert text.rstrip().endswith('OK')
    names=re.findall(r'^(test_\w+) \(([^\n]+)\) \.\.\. ',text,re.M)
    assert len(names)==count,(log,len(names))
    tests.extend({'name':name,'module':module,'status':'passed','log':log} for name,module in names)
node=(A/'node-recovery.log').read_text();assert 'pass 7' in node and 'fail 0' in node
operator={'evidence_basis':'owner supplied recovery request pt_whole_m5_recover_usage_20260909_02; not independently accessed by worker',
          'release':'reviewed-05','source_count':68,'deployed':True,'public_ui_active':True,'daily_cycle_enabled':True,'daily_cycle_time':'17:10 Asia/Seoul',
          'cycle_local_time':'2026-09-09 18:04 Asia/Seoul','news_published_count':300,'company_link_count':8,
          'yahoo_429_responses':1,'remaining_price_requests_stopped':11,'lock_released':True,'semantic_status':'partial',
          'independent_tests':{'total':108,'passed':107,'failed':1,'failure':'exact floating point equality in provider throttle preservation test','separate_tolerance_1e_12_and_following_assertions':'reported passed'},
          'provider_limit_resolved':None,'long_term_effect_verified':False,'economic_success_verified':False,
          'followup_only':[{'issue':'whole issue scope expiry banner shortly after publication','code_path':'terminal/analysis.py:97 -> terminal/query.py:44','cause_status':'possible code path confirmed; runtime minimum valid_until and policy hash comparison unfinished','modified':False},
                           {'issue':'legacy unauthenticated pjtmgr auth/me500','cause_status':'operator-reported middleware defect; not reproduced against production','modified':False}]}
(A/'operator-reported-status.json').write_text(json.dumps(operator,ensure_ascii=False,indent=2)+'\n')
validation={'recorded_at':now,'scope':'bounded provider throttle usage recovery','status':'local_implementation_passed',
            'environment':{'host':'Mac.ivarhem','account':'ivarhem','python':'3.14.7','node':'24.15.0','workspace':str(W)},
            'python':{'passed':50,'failed':0,'cases':tests},'node':{'passed':7,'failed':0,'log':'node-recovery.log','actual_renderer_html_count':4,'browser_executed':False},
            'fixture':{'path':'recovery-ui/fixture.json','sha256':sha(A/'recovery-ui/fixture.json'),'synthetic_only':True},
            'preserved_failure_log':'python-first.log','failure_classification':'new exact-equality assertion error, not the historical 111-test bucket failure',
            'return_assertion':{'expected':4.8,'reported_actual':4.800000000000004,'absolute_tolerance':1e-12,'observed_non_null_checked':True,'waiting_null_checked':True,'runtime_formula_unchanged':True},
            'release_verification':json.loads((A/'release-verification.json').read_text()),
            'candidate_count':69,'cumulative_changed_count':len(manifest['application_files']),'recovery_changed_count':len(manifest['recovery_application_files']),
            'candidate_manifest_sha256':manifest['candidate_manifest_sha256'],'source_bundle_sha256':manifest['source_bundle_sha256'],
            'actual_provider_requests':0,'model_calls':0,'production_access':False,'worker_deployment':False,'worker_schedule_changes':False,
            'not_repeated':['whole legacy111','large archive regression','full browser suite','full Linux execution tests'],
            'remaining':['provider cooldown resolution','later daily cycles and price-derived recommendation/performance','issue scope expiry semantics investigation','external unauthenticated auth middleware','long-term resource/demand/economic outcomes'],
            'operator_evidence':'operator-reported-status.json'}
(A/'validation-results.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2)+'\n')
shutil.copy2(A/'validation-results.json',C/'validation-results.json');shutil.copy2(A/'release-verification.json',C/'release-verification.json')
progress=json.loads((W/'WHOLE_REFACTOR_PROGRESS.json').read_text())
progress.update(updated_at=now,phase='implementation_complete',current_milestone='M5-provider-throttle',
                current_one='로컬 복구 완료: 수익률 허용오차/None 구분·문서·고정69개·영향 Python50/Node7 통과',
                next_one='operator가 최종 고정본을 확인; 이슈 범주 만료·외부 인증 문제는 별도 후속 검토',blockers=[],
                checkpoint_path='artifacts/m5-provider-throttle/final-candidate/source-manifest.json',test_results=validation,
                production_deployed=False,production_deployed_field_scope='this final69 documentation/test candidate; existing reviewed05 is operator-reported deployed',
                schedules_enabled=True,schedules_evidence='owner relayed operator activation, not worker reverified or changed',
                worker_production_changes=False,existing_operational_release=operator,independent_qa_complete=False,
                release_ready='local implementation complete; final69 operator verification distinct',natural_publication_verified=False,
                natural_publication_evidence='one 18:04 partial cycle reported by operator through owner; worker did not inspect production',
                remaining_operational_validation=validation['remaining'])
progress['completed_slices'].append('M5 최종69개·누적66/복구68 양방향 patch·bundle 검증; 복구 런타임 변경0')
(W/'WHOLE_REFACTOR_PROGRESS.json').write_text(json.dumps(progress,ensure_ascii=False,indent=2)+'\n')
refs=['M5_PROVIDER_THROTTLE_IMPLEMENTATION_REPORT.md','M5_PROVIDER_THROTTLE_CHANGED_FILES.json','WHOLE_REFACTOR_PROGRESS.json',
      'paper-trader/README.md','paper-trader/docs/provider-throttle.md','artifacts/m5-provider-throttle/OPERATOR.md',
      'artifacts/m5-provider-throttle/validation-results.json','artifacts/m5-provider-throttle/release-verification.json',
      'artifacts/m5-provider-throttle/operator-reported-status.json','artifacts/m5-provider-throttle/final-candidate/source-manifest.json',
      'artifacts/m5-provider-throttle/final-candidate/patch.diff','artifacts/m5-provider-throttle/final-candidate/recovery-only.patch','artifacts/m5-provider-throttle/final-candidate/source.tar.gz']
assert all((W/p).is_file() for p in refs)
status={'phase':'implementation_complete','summary':'M5 429 로컬 복구 완료. 수익률 검사만 1e-12/None 구분으로 수정하고 문서·고정69개를 완성했다. Python50/실제 renderer Node7 통과, 복구 런타임 변경0·양방향 patch 검증. reviewed-05 배포/18:04 뉴스300·연결8·429후11중지/일일예약 활성은 operator 전달 사실이다. worker 운영 접근·변경0. 공급자 제한 해제·이슈 전체 만료 배너·외부 auth500·지속 효과는 미검증/별도 후속이다.','artifact_refs':refs}
(W/'status.json').write_text(json.dumps(status,ensure_ascii=False,indent=2)+'\n')
print('status, progress, validation and final candidate handoff complete')
