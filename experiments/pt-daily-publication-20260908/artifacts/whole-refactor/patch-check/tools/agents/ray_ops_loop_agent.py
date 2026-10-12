#!/usr/bin/env python3
"""Ray Ops Loop for paper_trader batch health.

Read-only operator loop with small, recoverable observability fixes and a
structured review queue for repeated failures. No broker/order endpoints.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, time as dtime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from app.database import save_latest_artifact
except Exception:  # pragma: no cover
    save_latest_artifact = None

KST = ZoneInfo("Asia/Seoul")
STATE_PATH = ROOT / "state" / "ray_ops_loop_state.json"
QUEUE_PATH = ROOT / "state" / "ray_ops_review_queue.json"
TMP_REVIEW = Path("/tmp/ray_ops_review_latest.json")
TMP_QUEUE = Path("/tmp/ray_ops_review_queue_latest.json")
STATE_LATEST = ROOT / "state" / "latest"
STATIC_LATEST = ROOT / "static"


@dataclass(frozen=True)
class Watch:
    name: str
    status_path: Path | None
    log_path: Path | None
    stale_after_minutes: int
    expected_window: str = "always"
    allow_running: bool = False
    process_pattern: str | None = None


WATCHES = [
    Watch("market_data_freshness", Path("/tmp/market_data_freshness_status.json"), ROOT / "logs/market_data_freshness_cron.log", 150, process_pattern="run_market_data_freshness_cron"),
    Watch("next_trade_issue_context", Path("/tmp/next_trade_issue_context_status.json"), ROOT / "logs/next_trade_issue_context_cron.log", 150, allow_running=True, process_pattern="run_next_trade_issue_context_cron|next_trade_issue_context_agent"),
    Watch("research_pipeline", Path("/tmp/research_pipeline_status.json"), ROOT / "logs/research_pipeline_cron.log", 150, allow_running=True, process_pattern="research_pipeline_agent.py|run_research_org_cron"),
    Watch("profit_improvement_shadow", Path("/tmp/profit_improvement_monitor_latest.json"), ROOT / "logs/research_pipeline_cron.log", 150, allow_running=True, process_pattern="research_pipeline_agent.py|profit_improvement_monitor_agent.py"),
    Watch("validation_worker", Path("/tmp/validation_worker_status.json"), ROOT / "logs/validation_worker_cron.log", 18, process_pattern="run_validation_worker_cron|current_recommendation_validation_worker"),
    Watch("morning_recommendation_report", Path("/tmp/morning_recommendation_report_latest.json"), ROOT / "logs/morning_recommendation_report_cron.log", 30 * 60, expected_window="weekday_after_0845"),
    Watch("aftermarket_review", Path("/tmp/recommendation_aftermarket_review_latest.json"), ROOT / "logs/aftermarket_review_cron.log", 30 * 60, expected_window="weekday_after_2140"),
]


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime | None = None) -> str:
    return (dt or now_utc()).isoformat()


def read_json(path: Path | None) -> dict[str, Any] | None:
    if path is None or not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else {"items": data}


def file_age_minutes(path: Path | None, now_ts: float) -> float | None:
    if path is None or not path.exists():
        return None
    return max(0.0, (now_ts - path.stat().st_mtime) / 60.0)


def parsed_time(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        raw = str(value).replace("Z", "+00:00")
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=KST)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def status_time(data: dict[str, Any] | None, fallback_path: Path | None) -> datetime | None:
    if isinstance(data, dict):
        for key in ("last_run_at", "run_at", "last_ok_at", "updated_at"):
            dt = parsed_time(data.get(key))
            if dt:
                return dt
        contract = data.get("contract")
        if isinstance(contract, dict):
            dt = parsed_time(contract.get("run_at"))
            if dt:
                return dt
    if fallback_path and fallback_path.exists():
        return datetime.fromtimestamp(fallback_path.stat().st_mtime, tz=timezone.utc)
    return None


def is_expected_now(window: str, local_now: datetime) -> bool:
    if window == "always":
        return True
    if window.startswith("weekday") and local_now.weekday() >= 5:
        return False
    if window == "weekday_after_0845":
        return local_now.time() >= dtime(8, 45)
    if window == "weekday_after_2140":
        return local_now.time() >= dtime(21, 40)
    return True


def pgrep(pattern: str | None) -> list[str]:
    if not pattern:
        return []
    try:
        proc = subprocess.run(["pgrep", "-af", pattern], text=True, capture_output=True, timeout=5)
    except Exception:
        return []
    if proc.returncode != 0:
        return []
    return [line for line in proc.stdout.splitlines() if "pgrep -af" not in line and "ray_ops_loop_agent.py" not in line]



def load_fixture(path: str | None) -> dict[str, Any]:
    if not path:
        return {}
    data = read_json(Path(path))
    return data if isinstance(data, dict) else {}


def fixture_data_for(fixture: dict[str, Any], watch: Watch) -> dict[str, Any] | None:
    statuses = fixture.get("statuses") if isinstance(fixture.get("statuses"), dict) else {}
    value = statuses.get(watch.name)
    return value if isinstance(value, dict) else None


def fixture_log_age_for(fixture: dict[str, Any], watch: Watch) -> float | None:
    log_ages = fixture.get("log_age_minutes") if isinstance(fixture.get("log_age_minutes"), dict) else {}
    value = log_ages.get(watch.name)
    try:
        return float(value)
    except Exception:
        return None


def fixture_running_for(fixture: dict[str, Any], watch: Watch) -> list[str]:
    running = fixture.get("running") if isinstance(fixture.get("running"), dict) else {}
    value = running.get(watch.name)
    if isinstance(value, list):
        return [str(x) for x in value]
    if value:
        return [f"fixture:{watch.name}"]
    return []

def status_label(data: dict[str, Any] | None) -> str:
    if not isinstance(data, dict):
        return "missing"
    contract = data.get("contract") if isinstance(data.get("contract"), dict) else {}
    return str(data.get("status") or contract.get("status") or "unknown")


def item_count(data: dict[str, Any] | None) -> int:
    if not isinstance(data, dict):
        return 0
    for key in ("items", "recommendations", "rows", "candidates"):
        value = data.get(key)
        if isinstance(value, list):
            return len(value)
    for key in ("recommendation_count", "item_count", "items_total", "items_total_filtered"):
        value = data.get(key)
        if isinstance(value, int):
            return value
    return 0


def research_pipeline_status_superseded(data: dict[str, Any] | None, run_time: datetime | None) -> bool:
    if not isinstance(data, dict) or not run_time:
        return False
    rec_status = read_json(Path("/tmp/recommendations_status_latest.json"))
    recs = read_json(Path("/tmp/recommendations_latest.json"))
    validation = read_json(Path("/tmp/validation_worker_status.json"))
    current_validation = read_json(Path("/tmp/current_recommendation_validation_latest.json"))
    rec_time = max(
        (status_time(rec_status, Path("/tmp/recommendations_status_latest.json")) or datetime.fromtimestamp(0, tz=timezone.utc)),
        (status_time(recs, Path("/tmp/recommendations_latest.json")) or datetime.fromtimestamp(0, tz=timezone.utc)),
        (status_time(validation, Path("/tmp/validation_worker_status.json")) or datetime.fromtimestamp(0, tz=timezone.utc)),
        (status_time(current_validation, Path("/tmp/current_recommendation_validation_latest.json")) or datetime.fromtimestamp(0, tz=timezone.utc)),
    )
    rec_status_ok = status_label(rec_status) in {"ok", "healthy", "unknown"}
    validation_ok = status_label(validation) in {"ok", "healthy"}
    current_validation_ok = status_label(current_validation) in {"ok", "healthy"}
    rec_count = item_count(rec_status) or item_count(recs)
    return rec_time > run_time and rec_status_ok and rec_count > 0 and (validation_ok or current_validation_ok)


def load_state(path: Path = STATE_PATH) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o666)
    except PermissionError:
        pass


def latest_artifact_write(key: str, path: Path, payload: dict[str, Any]) -> None:
    if save_latest_artifact is None:
        return
    try:
        save_latest_artifact(key, payload, artifact_path=str(path), status=payload.get("status"), summary=str(payload.get("summary") or "")[:1000])
    except Exception:
        pass


def auto_recover_observability(actions: list[dict[str, Any]]) -> None:
    tmp_log = Path("/tmp/next_trade_issue_context_cron.log")
    repo_log = ROOT / "logs/next_trade_issue_context_cron.log"
    if tmp_log.exists() and (not repo_log.exists() or tmp_log.stat().st_mtime > repo_log.stat().st_mtime + 60):
        repo_log.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(tmp_log, repo_log)
        actions.append({"kind": "sync_log_mirror", "task": "next_trade_issue_context", "from": str(tmp_log), "to": str(repo_log)})


def assess_watch(watch: Watch, now: datetime, fixture: dict[str, Any] | None = None) -> dict[str, Any]:
    now_ts = now.timestamp()
    local_now = now.astimezone(KST)
    expected = is_expected_now(watch.expected_window, local_now)
    fixture = fixture or {}
    data = fixture_data_for(fixture, watch) if fixture else read_json(watch.status_path)
    st = status_label(data)
    run_time = status_time(data, None if fixture else watch.status_path)
    age = ((now - run_time).total_seconds() / 60.0) if run_time else None
    log_age = fixture_log_age_for(fixture, watch) if fixture else file_age_minutes(watch.log_path, now_ts)
    running = fixture_running_for(fixture, watch) if fixture else pgrep(watch.process_pattern)
    problems: list[str] = []
    classification = "ok"

    if not expected:
        classification = "expected_skip"
    elif data is None:
        classification = "stale"
        problems.append("missing_status_artifact")
    elif st in {"failed", "failed_or_locked", "needs_attention", "degraded"}:
        if watch.name == "research_pipeline" and research_pipeline_status_superseded(data, run_time):
            classification = "ok"
            problems.append(f"stale_status={st}_superseded_by_newer_recommendation_validation")
        else:
            classification = "failed" if st.startswith("failed") else "needs_attention"
            problems.append(f"status={st}")
    if expected and age is not None and age > watch.stale_after_minutes:
        if watch.allow_running and running:
            classification = "running_long"
            problems.append(f"running_with_stale_status_age={age:.0f}m")
        else:
            classification = "stale"
            problems.append(f"stale_status_age={age:.0f}m")
    if expected and log_age is None:
        classification = "stale" if classification == "ok" else classification
        problems.append("missing_log")
    elif expected and log_age is not None and log_age > watch.stale_after_minutes and not (watch.allow_running and running):
        classification = "stale" if classification == "ok" else classification
        problems.append(f"stale_log_age={log_age:.0f}m")

    return {
        "name": watch.name,
        "classification": classification,
        "status": st,
        "expected_now": expected,
        "last_run_at": run_time.isoformat() if run_time else None,
        "age_minutes": round(age, 1) if age is not None else None,
        "log_age_minutes": round(log_age, 1) if log_age is not None else None,
        "running_process_count": len(running),
        "problems": problems,
    }


def update_repetition_state(state: dict[str, Any], assessments: list[dict[str, Any]], now: datetime) -> list[dict[str, Any]]:
    tasks = state.setdefault("tasks", {})
    escalations: list[dict[str, Any]] = []
    for item in assessments:
        name = item["name"]
        bad = item["classification"] in {"stale", "failed", "needs_attention"}
        rec = tasks.setdefault(name, {})
        if bad:
            rec["consecutive_findings"] = int(rec.get("consecutive_findings") or 0) + 1
            rec["last_problem"] = item.get("problems")
            rec["last_bad_at"] = iso(now)
            if rec["consecutive_findings"] >= 2:
                escalations.append({
                    "task": name,
                    "severity": "needs_review" if rec["consecutive_findings"] < 3 else "needs_approval",
                    "consecutive_findings": rec["consecutive_findings"],
                    "problem": item.get("problems"),
                    "suggested_next_step": "Run focused Codex/Hermes structural review before another retry.",
                })
        else:
            rec["consecutive_findings"] = 0
            rec["last_ok_at"] = iso(now)
    state["updated_at"] = iso(now)
    return escalations


def build_review_queue(
    escalations: list[dict[str, Any]],
    now: datetime,
    queue_path: Path = QUEUE_PATH,
    assessments: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    existing = read_json(queue_path) or {"items": []}
    by_task = {str(item.get("task")): item for item in existing.get("items") or [] if isinstance(item, dict)}
    escalated_tasks = {str(esc.get("task")) for esc in escalations}
    assessment_by_task = {str(item.get("name")): item for item in (assessments or []) if isinstance(item, dict)}

    # Repeated-failure queue items must clear after the watched task becomes
    # healthy again. Otherwise Ray Ops keeps asking for approval after the
    # underlying status has already recovered.
    for task, assessment in assessment_by_task.items():
        item = by_task.get(task)
        if not item or item.get("status") != "open" or task in escalated_tasks:
            continue
        if assessment.get("classification") not in {"stale", "failed", "needs_attention"}:
            item["status"] = "resolved"
            item["resolved_at"] = iso(now)
            item["updated_at"] = iso(now)
            item["resolution"] = "latest_watch_assessment_ok"

    for esc in escalations:
        item = by_task.get(esc["task"], {})
        item.update(esc)
        item.setdefault("created_at", iso(now))
        item["updated_at"] = iso(now)
        item["status"] = "open"
        item["real_trading"] = False
        by_task[esc["task"]] = item
    items = sorted(by_task.values(), key=lambda x: (x.get("status") == "open", x.get("updated_at") or ""), reverse=True)
    open_count = sum(1 for item in items if item.get("status") == "open")
    queue_status = "needs_approval" if any(item.get("severity") == "needs_approval" for item in items if item.get("status") == "open") else ("needs_review" if open_count else "ok")
    return {
        "run_at": iso(now),
        "status": queue_status,
        "open_count": open_count,
        "items": items[:50],
        "contract": {
            "schema": "paper_trader.agent_contract.v1",
            "agent": "ray_ops_loop_agent",
            "status": queue_status,
            "warnings": [f"{e['task']}: {e['problem']}" for e in escalations],
            "next_actions": ["Review repeated batch failures before retrying or patching."] if escalations else [],
            "metrics": {"escalation_count": len(escalations), "open_count": open_count},
        },
    }


def run_pt_review() -> dict[str, Any] | None:
    helper = ROOT / "tools/agents/pt_review.py"
    if not helper.exists():
        return None
    try:
        proc = subprocess.run([sys.executable, str(helper), "--json"], cwd=ROOT, text=True, capture_output=True, timeout=45)
    except Exception as exc:
        return {"status": "failed", "summary": f"pt_review invocation failed: {exc}"}
    try:
        return json.loads(proc.stdout)
    except Exception:
        return {"status": "failed" if proc.returncode else "unknown", "summary": proc.stdout[-1000:] or proc.stderr[-1000:]}


def main() -> int:
    parser = argparse.ArgumentParser(description="Ray autonomous paper_trader ops loop")
    parser.add_argument("--no-auto-recover", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--fixture", help="Read synthetic status/log/running inputs from JSON for dry-run tests")
    parser.add_argument("--state-path", default=str(STATE_PATH), help="Override repetition state path")
    parser.add_argument("--queue-path", default=str(QUEUE_PATH), help="Override review queue path")
    parser.add_argument("--output", default=str(TMP_REVIEW), help="Override review output path")
    parser.add_argument("--queue-output", default=str(TMP_QUEUE), help="Override queue output path")
    parser.add_argument("--dry-run", action="store_true", help="Do not write canonical state/latest/static/latest_artifacts")
    args = parser.parse_args()

    now = now_utc()
    fixture = load_fixture(args.fixture)
    state_path = Path(args.state_path)
    queue_path = Path(args.queue_path)
    output_path = Path(args.output)
    queue_output_path = Path(args.queue_output)
    actions: list[dict[str, Any]] = []
    if not args.no_auto_recover and not args.dry_run and not fixture:
        auto_recover_observability(actions)
    assessments = [assess_watch(w, now, fixture) for w in WATCHES]
    state = load_state(state_path)
    escalations = update_repetition_state(state, assessments, now)
    queue = build_review_queue(escalations, now, queue_path, assessments)
    pt_review = None if fixture else run_pt_review()

    bad = [a for a in assessments if a["classification"] in {"stale", "failed", "needs_attention"}]
    auto = bool(actions)
    status = "needs_approval" if any(e.get("severity") == "needs_approval" for e in escalations) else ("needs_review" if escalations else ("needs_attention" if bad else ("auto_recovered" if auto else "ok")))
    report = {
        "run_at": iso(now),
        "mode": "ray_ops_loop",
        "real_trading": False,
        "status": status,
        "summary": "ok" if status == "ok" else f"{len(bad)} issue(s), {len(escalations)} escalation(s), {len(actions)} auto action(s)",
        "assessments": assessments,
        "auto_actions": actions,
        "escalations": escalations,
        "pt_review": {k: pt_review.get(k) for k in ("status", "summary", "problems", "next_actions") if isinstance(pt_review, dict) and k in pt_review} if isinstance(pt_review, dict) else None,
        "boundaries": {
            "auto_allowed": ["observability sync", "read-only status assessment", "review queue creation"],
            "approval_required": ["DB destructive change", "service restart with impact", "production config change", "broker/order action"],
        },
        "contract": {
            "schema": "paper_trader.agent_contract.v1",
            "agent": "ray_ops_loop_agent",
            "status": status,
            "run_at": iso(now),
            "inputs": {"watch_count": len(WATCHES)},
            "outputs": {"assessment_count": len(assessments), "auto_action_count": len(actions), "escalation_count": len(escalations)},
            "warnings": [f"{a['name']}: {', '.join(a['problems'])}" for a in bad] + [f"escalated:{e['task']}" for e in escalations],
            "next_actions": ["Inspect ray_ops_review_queue_latest.json and run focused review for open escalations."] if escalations else [],
            "metrics": {"bad_count": len(bad), "auto_action_count": len(actions), "escalation_count": len(escalations)},
        },
    }

    save_json(state_path, state)
    save_json(output_path, report)
    save_json(queue_path, queue)
    save_json(queue_output_path, queue)
    if not args.dry_run and not fixture:
        save_json(STATE_LATEST / output_path.name, report)
        save_json(STATIC_LATEST / output_path.name, report)
        save_json(STATE_LATEST / queue_output_path.name, queue)
        latest_artifact_write("ray_ops_review_latest", output_path, report)
        latest_artifact_write("ray_ops_review_queue_latest", queue_output_path, queue)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(json.dumps({"status": status, "bad_count": len(bad), "auto_actions": actions, "escalations": escalations}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
