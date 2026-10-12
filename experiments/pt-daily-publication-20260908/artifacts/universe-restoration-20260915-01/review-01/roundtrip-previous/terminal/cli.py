"""Explicit job/maintenance commands. No scheduler or remote execution."""
import argparse
import json
import os
import sys
from pathlib import Path
from . import service, publication, execution
from .producer import produce
from .performance import evaluate
from .domain import canonical, utcnow, identity

ROOT = Path(__file__).resolve().parents[1]


def preview(root, job, input_path):
    config = execution.read_json(root / "configs/terminal-jobs.json")
    spec = config.get("jobs", {}).get(job)
    if not spec:
        raise ValueError("job_not_registered")
    return {"job": job, "state": config.get("state", "unknown"), "admission_reason": execution.maintenance(root),
            "timeout_seconds": spec.get("timeout_seconds"), "will_execute": False,
            "command": [sys.executable, "-m", "terminal.cli", "--root",str(root.resolve()), "run", job, "--input", str(Path(input_path).resolve())]}


def parser():
    p = argparse.ArgumentParser(description="Paper-only terminal commands; paused by default")
    p.add_argument("--root", type=Path, default=ROOT)
    commands = p.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    commands.add_parser("init-universe",help="Add registry metadata to an existing analysis DB; no policy activation or network")
    sub=commands.add_parser('paper-simulate',help='Explicit synthetic isolated simulation only; never scheduled')
    sub.add_argument('--input',type=Path,required=True)
    sub.add_argument('--isolated',action='store_true')
    sub=commands.add_parser('paper-repeat',help='Explicit synthetic repeat plan; no scheduling')
    sub.add_argument('--input',type=Path,required=True)
    sub.add_argument('--isolated',action='store_true')
    for name in ("preview", "run", "_worker"):
        sub = commands.add_parser(name)
        sub.add_argument("job", choices=("cycle", "observe", "recover"))
        sub.add_argument("--input", type=Path, required=True)
        sub.add_argument("--isolated", action="store_true")
    sub = commands.add_parser("recover")
    sub.add_argument("--isolated", action="store_true")
    commands.add_parser("set-policy")
    sub = commands.add_parser("register-archive")
    sub.add_argument("--source", type=Path, required=True)
    sub.add_argument("--kind", choices=("main", "evidence"), required=True)
    sub.add_argument("--snapshot-at", required=True)
    sub.add_argument("--sha256")
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    root = args.root.resolve()
    a, r = root/"state/terminal/analysis.sqlite3", root/"state/terminal/read.sqlite3"
    policy = root/"configs/terminal-policy.json"
    if args.command=='paper-repeat':
        if not args.isolated:raise ValueError('isolated_paper_plan_only')
        if args.input.stat().st_size>200000:raise ValueError('plan_input_limit')
        result=service.repeat_paper(a,r,json.loads(args.input.read_text()),isolated=True)
        print(canonical({k:result[k] for k in ('plan_id','state','cursor','last_attempt')}));return 0
    if args.command=='paper-simulate':
        if not args.isolated:raise ValueError('isolated_paper_only')
        if args.input.stat().st_size>200000:raise ValueError('simulation_input_limit')
        result=service.simulate_paper(a,r,json.loads(args.input.read_text()),isolated=True)
        print(canonical({'evaluation_id':result['evaluation_id'],'revision':result['revision'],'last_attempt':result['last_attempt']}))
        return 0
    if args.command == "preview":
        print(canonical(preview(root,args.job,args.input)))
        return 0
    if args.command == "init-universe":
        if not a.is_file():raise ValueError("existing_analysis_database_required")
        from .universe_store import initialize
        initialize(a)
        return 0
    if args.command == "init":
        service.initialize(a,r,service.load_policy(policy))
        publication.publish_document(r,"operations","maintenance",{"state":"paused" if execution.maintenance(root)=="maintenance_paused" else "unknown", "label":"연구 실행 정책", "summary":"예약과 실제 실행 상태는 operator가 별도로 확인해야 해.","recorded_at":utcnow()})
        return 0
    if args.command == "set-policy":
        selected=service.load_policy(policy)
        publication.set_policy(r,selected["version"],identity(selected))
        return 0
    if args.command == "register-archive":
        from .migration import register
        receipt=register(args.source,r,kind=args.kind,snapshot_at=args.snapshot_at,expected_sha256=args.sha256)
        print(canonical({k:receipt[k] for k in ("id","kind","sha256","tables","reused","cross_database_atomic")}))
        return 0
    if args.command == "recover":
        return main(["--root",str(root),"run","recover","--input",str(root),*(["--isolated"] if args.isolated else [])])
    if args.command == "run":
        plan=preview(root,args.job,args.input)
        report=root/"state/terminal_execution/result.json"
        command=[sys.executable,"-m","terminal.cli","--root",str(root),"_worker",args.job,"--input",str(args.input.resolve())]
        if args.isolated:command.append("--isolated")
        code=execution.supervise(root,command,timeout=plan["timeout_seconds"],report_path=report)
        state=execution.read_json(root/"state/terminal_execution/status.json")
        # Do not publish execution state before supervision has verified cleanup.
        if r.exists():
            for kind in ("last_attempt","last_entry_decision"):
                if state.get(kind):publication.publish_document(r,"operations",kind,state[kind])
        return code
    if not execution.inherited_lease(root):
        print(canonical({"state":"not_executed","reason":"owned_execution_required"}));return 78
    raw=json.loads(args.input.read_text()) if args.job!="recover" else None
    if args.job=="recover":
        receipts=service.recover(a,r,isolated=args.isolated)
        result={"state":"completed" if all(r["outcome"] in ("published","zero") for r in receipts) else "partial","receipts":receipts}
    elif args.job=="cycle":
        if raw.get("schema")=="pt.acquisition.v1":
            from .acquisition import collect
            raw=collect(a,raw,os.environ["PT_RESEARCH_EXECUTION_ID"],policy=service.load_policy(policy))
        result=service.cycle(a,r,produce(raw) if raw.get("schema")=="pt.source_bundle.v1" else raw,
                             policy=service.load_policy(policy),isolated=args.isolated)
    else:
        service.observe(a,r,raw,isolated=args.isolated)
        result={"state":"completed","run_id":os.environ["PT_RESEARCH_EXECUTION_ID"]}
    execution.atomic(root/"state/terminal_execution/result.json",dict(result,
        batch_execution_id=os.environ["PT_RESEARCH_EXECUTION_ID"],pipeline_run_id=result.get("run_id"),
        status="ok" if result["state"]=="completed" else result["state"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
