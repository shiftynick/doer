from __future__ import annotations

import json
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..engine.context import RunContext
from ..engine.executor import execute_flow
from ..engine.parser import parse_flow
from ..engine.validator import validate_flow

_executor: ThreadPoolExecutor | None = None
_futures: dict[str, threading.Thread] = {}
_lock = threading.Lock()


def _ensure_executor() -> ThreadPoolExecutor:
    global _executor
    if _executor is None:
        _executor = ThreadPoolExecutor(max_workers=8, thread_name_prefix="doer-run")
    return _executor


def _run_thread(flow_dict: dict, ctx: RunContext) -> None:
    execute_flow(flow_dict, ctx)


def start_run(
    xml: str,
    artifacts_dir: Path,
    allowed_dirs: list[Path],
    default_max_concurrency: int,
    default_retry: int,
    default_timeout_ms: int,
    max_bytes_read_per_run: int | None = None,
    max_bytes_write_per_run: int | None = None,
    run_id: str | None = None,
    dry_run: bool = False,
) -> str:
    run_id = run_id or str(uuid.uuid4())
    run_dir = artifacts_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    flow_xml_path = run_dir / "flow.xml"
    tmp = flow_xml_path.with_suffix(".tmp")
    tmp.write_text(xml, encoding="utf-8")
    tmp.replace(flow_xml_path)

    # Parse and validate
    parsed = parse_flow(flow_xml_path)
    issues = validate_flow(parsed, flow_xml_path)
    if issues:
        raise ValueError("; ".join(issues))

    # Build context
    ctx = RunContext(
        variables=parsed.get("variables", {}) or {},
        dry_run=bool(dry_run),
        allowed_dirs=allowed_dirs,
        artifacts_dir=artifacts_dir,
        run_id=run_id,
        default_max_concurrency=int(default_max_concurrency or 4),
        default_retry=int(default_retry or 0),
        default_timeout_ms=int(default_timeout_ms or 0),
        max_bytes_read_per_run=max_bytes_read_per_run,
        max_bytes_write_per_run=max_bytes_write_per_run,
    )

    # Launch
    def _target() -> None:
        try:
            _run_thread(parsed, ctx)
        except Exception:
            # Executor already logs run_end with error via EventLogger
            pass

    t = threading.Thread(target=_target, name=f"run-{run_id}", daemon=True)
    t.start()
    with _lock:
        _futures[run_id] = t
    return run_id


def _events_path(artifacts_dir: Path, run_id: str) -> Path:
    return artifacts_dir / run_id / "events.jsonl"


def summarize_run(artifacts_dir: Path, run_id: str) -> dict:
    f = _events_path(artifacts_dir, run_id)
    status = "unknown"
    started_at = None
    ended_at = None
    last_ts = None
    num = 0
    name = None
    if not f.exists():
        return {
            "run_id": run_id,
            "name": name,
            "status": status,
            "started_at": started_at,
            "ended_at": ended_at,
            "last_event_ts": last_ts,
            "num_events": num,
        }
    for line in f.read_text(encoding="utf-8").splitlines():
        num += 1
        try:
            rec = json.loads(line)
        except Exception:
            continue
        ts = rec.get("ts")
        if isinstance(ts, (int, float)):
            last_ts = ts
        et = rec.get("type")
        if et == "run_start":
            started_at = rec.get("ts", started_at)
            name = rec.get("name", name)
            status = "running"
        if et == "run_end":
            ended_at = rec.get("ts", ended_at)
            status = rec.get("status", status) or status
    return {
        "run_id": run_id,
        "name": name,
        "status": status,
        "started_at": started_at,
        "ended_at": ended_at,
        "last_event_ts": last_ts,
        "num_events": num,
    }


def list_runs(artifacts_dir: Path, limit: int = 50, offset: int = 0) -> tuple[list[dict], int]:
    if not artifacts_dir.exists():
        return [], 0
    run_ids = [p.name for p in artifacts_dir.iterdir() if p.is_dir()]
    run_ids.sort(reverse=True)
    total = len(run_ids)
    items: list[dict] = []
    for run_id in run_ids[offset : offset + limit]:
        items.append(summarize_run(artifacts_dir, run_id))
    return items, total

