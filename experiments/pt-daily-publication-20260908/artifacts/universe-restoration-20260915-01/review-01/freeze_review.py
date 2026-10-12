"""Source-only two-baseline freeze and reversible patch verification, local copies only."""
import ast,difflib,hashlib,json,os,shutil,subprocess,tarfile
from pathlib import Path
from datetime import datetime,timezone
Q=Path(__file__).resolve().parent;A=Q.parent;W=A.parents[1];R=W/'paper-trader';F=Q/'final-candidate'
P=W/'artifacts/price-recovery-20260915-01/review/compat-01'
bases={'previous':A,'deployed':P}
base={k:json.loads((p/'source-manifest.json').read_text()) for k,p in bases.items()}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(A/'source-manifest.json')=='55970ee9a50a7f0b37088f1a885b1f7a1fe0b9ed15a1da9a3e97975e5b86c288'
assert sha(P/'source-manifest.json')=='a733ea5719220d5becaa739f3f3b1a33febb31c4bebe974a3ec3267b66943782'
extra=['terminal/universe_names.py','docs/universe-identity-observations.json','docs/task-specs/2026-09-15-universe-review.md',
       'tests_terminal/test_universe_review.py','tests_terminal/build_universe_review_fixture.py','tests_terminal/test_universe_review_ui.mjs']
paths=sorted(set(base['previous'])|set(extra));dest=F/'source';dest.mkdir(parents=True,exist_ok=False)
final={}
for path in paths:
    p=R/path;assert p.is_file() and not p.is_symlink()
    out=dest/path;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,out);final[path]=sha(out)
def dump(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
dump(F/'source-manifest.json',final);changed={};verified=[]
for kind,prior in base.items():
    directory=bases[kind]/'final-candidate/source';forward=[];reverse=[];changed[kind]=[]
    dump(F/(kind+'-baseline-manifest.json'),prior)
    for path in paths:
        before=directory/path;after=dest/path
        if path in prior:assert sha(before)==prior[path]
        if prior.get(path)==final[path]:continue
        changed[kind].append({'path':path,'operation':'modify' if path in prior else 'add','baseline_sha256':prior.get(path),'implemented_sha256':final[path],'bytes':after.stat().st_size})
        old=before.read_text().splitlines(True) if path in prior else [];new=after.read_text().splitlines(True)
        forward.extend(difflib.unified_diff(old,new,fromfile='a/'+path if path in prior else '/dev/null',tofile='b/'+path))
        reverse.extend(difflib.unified_diff(new,old,fromfile='a/'+path,tofile='b/'+path if path in prior else '/dev/null'))
    prefix='' if kind=='previous' else 'deployment.'
    (F/(prefix+'patch.diff')).write_text(''.join(forward));(F/(prefix+'rollback.diff')).write_text(''.join(reverse))
    scratch=Q/('roundtrip-'+kind);scratch.mkdir(exist_ok=False)
    for path in prior:
        out=scratch/path;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(directory/path,out)
    for patch,expected in [('patch.diff',final),('rollback.diff',prior)]:
        result=subprocess.run(['patch','-E','-p1','--batch','-i',str(F/(prefix+patch))],cwd=scratch,env=dict(os.environ,TMPDIR=str(scratch)),capture_output=True,text=True)
        (Q/(kind+'-'+patch+'.log')).write_text(result.stdout+result.stderr);assert result.returncode==0,result.stderr
        for path,h in expected.items():assert sha(scratch/path)==h,path
        if patch=='rollback.diff':
            for path in final.keys()-prior.keys():assert not (scratch/path).exists(),path
        verified.append(kind+'-'+patch)
with tarfile.open(F/'source.tar.gz','w:gz') as archive:
    for path in paths:archive.add(dest/path,arcname=path,recursive=False)
with tarfile.open(F/'source.tar.gz') as ar:
    assert sorted(ar.getnames())==paths
    for member in ar.getmembers():assert member.isfile() and hashlib.sha256(ar.extractfile(member).read()).hexdigest()==final[member.name]
evidence=['official-master-oracle-report.json','official-master-oracle-identities.json','operator-identity-probe.json']
official=['download-receipt.json','kospi_code.mst.zip','kosdaq_code.mst.zip','nasmst.cod.zip','nysmst.cod.zip','amsmst.cod.zip','kis_kospi_code_mst.py','kis_kosdaq_code_mst.py','overseas_stock_code.py']
with tarfile.open(F/'public-evidence.tar.gz','w:gz') as archive:
    for path in evidence+['official/'+s for s in official]:archive.add(A/'evidence'/path,arcname=path,recursive=False)
dump(F/'changed-files.json',{'previous_candidate_changes':changed['previous'],'deployed_126_changes':changed['deployed'],'source_count':len(final),'baseline_manifest_sha256':{k:sha(p/'source-manifest.json') for k,p in bases.items()}})
protected=[p for p in base['previous'] if p.startswith(('terminal/paper_','terminal/assets/paper-'))]
protected+=['terminal/qualification.py','terminal/publication.py','terminal/query.py','terminal/web.py','terminal/execution.py','terminal/kis_credentials.py','terminal/kis_transport.py','terminal/kis_prices.py','terminal/provider_throttle.py','terminal/policy.py','terminal/research_price_plan.py','terminal/assets/views.js','terminal/assets/tokens.css','terminal/assets/components.js','terminal/assets/app.js','configs/terminal-policy.json','configs/terminal-jobs.json']
for path in protected:assert final[path]==base['previous'][path],path
dump(F/'protected-contracts.json',{'same_as_first_140':{p:final[p] for p in sorted(set(protected))},'source_bundle_excludes':['credentials','token cache','state','database','article bodies','operational data']})
dump(F/'release.json',{'frozen_at':datetime.now(timezone.utc).isoformat(),'source_count':len(final),'previous_changes':len(changed['previous']),'deployed_changes':len(changed['deployed']),
 'manifest_sha256':sha(F/'source-manifest.json'),'source_archive_sha256':sha(F/'source.tar.gz'),'evidence_archive_sha256':sha(F/'public-evidence.tar.gz'),
 'patch_roundtrip_checks':verified,'archive_and_working_hashes_verified':True,'release_ready':False,'operator_qa_complete':False,'production_deployed':False})
print((F/'release.json').read_text())
