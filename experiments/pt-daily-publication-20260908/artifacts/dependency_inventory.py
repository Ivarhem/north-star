"""Extract actual ordered add calls and literal reads; do not execute pipeline."""
import ast
import json
from pathlib import Path
import sys
BASE=Path(__file__).resolve().parent.parent
ROOT=BASE/'paper-trader'
sys.path.insert(0,str(ROOT))
from tools.agents.lib.stage_manifest import declared_stage_metadata,load_pipeline_config
tree=ast.parse((ROOT/'tools/agents/research_pipeline_agent.py').read_text())
config=load_pipeline_config()
rows=[]
for node in sorted(ast.walk(tree),key=lambda n:getattr(n,'lineno',0)):
    if not isinstance(node,ast.Call) or not isinstance(node.func,ast.Name) or node.func.id!='add' or not node.args or not isinstance(node.args[0],ast.Constant):
        continue
    name=node.args[0].value
    meta=declared_stage_metadata(config,name)
    def literal(n,default):
        try:return ast.literal_eval(n)
        except (ValueError,TypeError):return default
    cmd=literal(node.args[1],[]) if len(node.args)>1 else []
    if not cmd and len(node.args)>1 and isinstance(node.args[1],ast.List):
        cmd=[n.value for n in node.args[1].elts if isinstance(n,ast.Constant)]
    produces=literal(node.args[2],[]) if len(node.args)>2 else meta.get('produces',[])
    consumes=meta.get('consumes',[])[:]
    for kw in node.keywords:
        if kw.arg=='consumes':consumes+=literal(kw.value,[])
    literal_reads=[]
    if cmd and isinstance(cmd[0],str) and (ROOT/cmd[0]).is_file():
        agent_tree=ast.parse((ROOT/cmd[0]).read_text())
        for call in ast.walk(agent_tree):
            if isinstance(call,ast.Call) and call.args:
                func=call.func.id if isinstance(call.func,ast.Name) else ''
                if func in ('load','read_json','latest_artifact','load_json','read_tmp_json') and isinstance(call.args[0],ast.Constant) and isinstance(call.args[0].value,str):
                    value=call.args[0].value
                    if 'latest' in value:literal_reads.append(value)
    rows.append({'stage':name,'line':node.lineno,'agent_source':cmd[0] if cmd else None,
                 'required_inputs':sorted(set(consumes)), 'literal_reads':sorted(set(literal_reads)),
                 'outputs':produces,'writes':meta.get('writes',produces),'lifecycle':meta['lifecycle'],
                 'recommendation_or_required_gate':meta['required'] or meta.get('recommendation_gate',False)})
for row in rows:
    names={Path(p).name.removesuffix('.json') for p in row['outputs']}
    row['consumers']=[r['stage'] for r in rows if r is not row and names.intersection(Path(p).name.removesuffix('.json') for p in r['required_inputs']+r['literal_reads'])]
(BASE/'artifacts/dependency-inventory.json').write_text(json.dumps({'method':'AST ordered add calls plus declared inputs and direct literal reads; dynamic/library reads require manual review below',
    'boundary':'after profit_improvement_monitor; before strategy_director','stages':rows},indent=2))
lines=['| 단계 | 필수/선언 입력; 직접 읽기 | 출력 | 소비처 | 게이트/수명주기 |','|---|---|---|---|---|']
for r in rows:
    short=lambda values:', '.join(Path(x).name for x in values) or '선언 없음'
    lines.append('| '+r['stage']+' | '+short(sorted(set(r['required_inputs']+r['literal_reads'])))+' | '+short(r['outputs'])+' | '+(', '.join(r['consumers']) or '아래 수동 감사/외부 조회')+' | '+('필수' if r['recommendation_or_required_gate'] else '선택 정책')+' / '+r['lifecycle']+' |')
(BASE/'artifacts/dependency-table.md').write_text('\n'.join(lines)+'\n')
