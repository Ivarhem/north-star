import json,hashlib,shutil,datetime
from pathlib import Path
w=Path(__file__).resolve().parents[2];a=w/'artifacts/m5-provider-throttle';p=w/'artifacts/m5-news-link/M5-news-fixed-candidate'
b=json.loads((p/'source-manifest.json').read_text())
assert len(b)==66
assert all(hashlib.sha256((w/'paper-trader'/x).read_bytes()).hexdigest()==h for x,h in b.items())
(a/'baseline').mkdir(parents=True,exist_ok=False)
shutil.copytree(p/'source',a/'baseline/source');shutil.copy2(p/'source-manifest.json',a/'baseline/source-manifest.json')
now=datetime.datetime.now(datetime.timezone.utc).isoformat();progress=json.loads((w/'WHOLE_REFACTOR_PROGRESS.json').read_text())
progress.update(updated_at=now,phase='implementation_review',current_milestone='M5-provider-throttle',current_one='66개 F5 고정본 보존; host별 429 대기 계약 구현',next_one='실제 수집→게시→성과→화면 합성 검증',blockers=[],production_deployed=False,schedules_enabled=False,checkpoint_path='artifacts/m5-provider-throttle/baseline/source-manifest.json')
(w/'WHOLE_REFACTOR_PROGRESS.json').write_text(json.dumps(progress,ensure_ascii=False,indent=2)+'\n')
print('baseline66 verified and preserved')
