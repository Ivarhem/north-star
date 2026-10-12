#!/usr/bin/env python3
"""Wrapper status adapter. No execution, schedule, credentials or broker access."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.agents.lib.feature_state import read_feature_artifact
from tools.agents.lib.pipeline_state import apply_pipeline_state, build_pipeline_state, run_identity, compact_pipeline_status


def finalize(report, previous, *, returncode, started_at, ended_at, error=""):
    # A wrapper never borrows identity from an earlier successful pipeline.
    existing = report.get("state_model") or {}
    same = report.get("started_at") == started_at or report.get("wrapper_started_at") == started_at or (
        (existing.get("last_attempt") or {}).get("wrapper_started_at") == started_at)
    attempt = None
    if returncode != 0 or not same:
        running = (previous.get('state_model') or {}).get('last_attempt') or {}
        known_running = running.get('wrapper_started_at') == started_at
        attempt = {"run_id": run_identity(report) if same else running.get('run_id') if known_running else None,
                   "state": "failed" if returncode else "unknown", "started_at": started_at,
                   "completed_at": ended_at, "returncode": returncode, "reason": error or "wrapper result identity unverified"}
    model = build_pipeline_state(report, previous, attempt=attempt)
    return compact_pipeline_status(report, model)


def waiting_status(report, previous, *, at, reason):
    model = build_pipeline_state(report, previous)
    if model['status'] != 'running':
        model = build_pipeline_state(report, previous, attempt={
            'run_id': None, 'state': 'waiting', 'started_at': None, 'completed_at': at,
            'reason': reason, 'execution_started': False})
    payload = compact_pipeline_status(report, model)
    payload['last_skip_at'] = at
    payload['scheduling_decision'] = {'at': at, 'reason': reason, 'execution_started': False}
    return payload


def write_status(payload, path, mirror_paths=()):
    # Each file is atomically replaced; mixed snapshots remain detectable by version.
    for target in (Path(path), *(Path(p) for p in mirror_paths)):
        temp = target.with_name(target.name + ".pending")
        temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--status", required=True)
    parser.add_argument("--latest", required=True)
    parser.add_argument("--started-at", required=True)
    parser.add_argument("--returncode", type=int, required=True)
    parser.add_argument("--error-file")
    parser.add_argument("--mirror", action="append", default=[])
    parser.add_argument("--skip-reason")
    args = parser.parse_args()
    report, previous = read_feature_artifact(Path(args.latest)), read_feature_artifact(Path(args.status))
    error = Path(args.error_file).read_text(errors="replace")[-2000:] if args.error_file and Path(args.error_file).exists() else ""
    payload = waiting_status(report, previous, at=args.started_at, reason=args.skip_reason) if args.skip_reason else finalize(
        report, previous, returncode=args.returncode, started_at=args.started_at,
        ended_at=datetime.now(timezone.utc).isoformat(), error=error)
    write_status(payload, args.status, args.mirror)
    print(json.dumps(payload["state_model"], ensure_ascii=False))


if __name__ == "__main__":
    main()
