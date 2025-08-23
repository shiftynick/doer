from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, StreamingResponse

from ..config import get_settings
from ..models import ArtifactItem, ArtifactsListResponse, ResumeRequest, RunRequest, RunResponse, RunsResponse, RunSummary
from ..runs import list_runs as _list_runs
from ..runs import start_run as _start_run
from ..runs import summarize_run as _summarize_run
from ..sse import sse_tail_events

router = APIRouter()


@router.post("/run", response_model=RunResponse)
def run(req: RunRequest) -> RunResponse:
    settings = get_settings()
    artifacts_dir = Path(req.artifacts_dir).resolve() if req.artifacts_dir else settings.artifacts_dir
    allowed_dirs = [Path(p).resolve() for p in (req.allowed_dirs or settings.allowed_dirs)]
    try:
        run_id = _start_run(
            xml=req.xml,
            artifacts_dir=artifacts_dir,
            allowed_dirs=allowed_dirs,
            default_max_concurrency=req.max_concurrency or settings.default_max_concurrency,
            default_retry=req.default_retry or settings.default_retry,
            default_timeout_ms=req.default_timeout_ms or settings.default_timeout_ms,
            max_bytes_read_per_run=req.max_bytes_read_per_run or settings.max_bytes_read_per_run,
            max_bytes_write_per_run=req.max_bytes_write_per_run or settings.max_bytes_write_per_run,
            run_id=req.run_id,
            dry_run=bool(req.dry_run),
        )
        return RunResponse(run_id=run_id, status="accepted")
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/runs", response_model=RunsResponse)
def list_runs(limit: int = 50, offset: int = 0) -> RunsResponse:
    settings = get_settings()
    items, total = _list_runs(settings.artifacts_dir, limit=limit, offset=offset)
    return RunsResponse(runs=[RunSummary(**x) for x in items], total=total)


@router.get("/runs/{run_id}", response_model=RunSummary)
def get_run(run_id: str) -> RunSummary:
    settings = get_settings()
    summary = _summarize_run(settings.artifacts_dir, run_id)
    if summary["status"] == "unknown" and summary["num_events"] == 0:
        # If no events file, still return 404 for clarity
        raise HTTPException(status_code=404, detail="Run not found")
    return RunSummary(**summary)


@router.get("/runs/{run_id}/events")
def events(run_id: str, tail: int | None = None) -> StreamingResponse:
    settings = get_settings()
    events_path = settings.artifacts_dir / run_id / "events.jsonl"
    if not events_path.exists():
        # Stream anyway; if file appears later, client will receive frames
        pass
    gen = sse_tail_events(events_path, tail=tail or 0)
    return StreamingResponse(gen, media_type="text/event-stream")


@router.post("/runs/{run_id}/resume", response_model=RunResponse)
def resume(run_id: str, body: ResumeRequest | None = None) -> RunResponse:
    settings = get_settings()
    run_dir = settings.artifacts_dir / run_id
    if not run_dir.exists():
        raise HTTPException(status_code=404, detail="Run not found")
    xml_text = (body.xml if body else None)
    if not xml_text:
        flow_xml = run_dir / "flow.xml"
        if not flow_xml.exists():
            raise HTTPException(status_code=400, detail="No existing flow.xml to resume")
        xml_text = flow_xml.read_text(encoding="utf-8")
    # Start new execution against same run_id to leverage checkpoints.json
    _start_run(
        xml=xml_text,
        artifacts_dir=settings.artifacts_dir,
        allowed_dirs=settings.allowed_dirs,
        default_max_concurrency=settings.default_max_concurrency,
        default_retry=settings.default_retry,
        default_timeout_ms=settings.default_timeout_ms,
        max_bytes_read_per_run=settings.max_bytes_read_per_run,
        max_bytes_write_per_run=settings.max_bytes_write_per_run,
        run_id=run_id,
        dry_run=False,
    )
    return RunResponse(run_id=run_id, status="accepted")


@router.get("/runs/{run_id}/artifacts", response_model=ArtifactsListResponse)
def list_artifacts(run_id: str) -> ArtifactsListResponse:
    settings = get_settings()
    run_dir = settings.artifacts_dir / run_id
    if not run_dir.exists():
        raise HTTPException(status_code=404, detail="Run not found")
    files: list[ArtifactItem] = []
    for p in sorted(run_dir.rglob("*")):
        if p.is_file():
            stat = p.stat()
            rel = str(p.relative_to(run_dir))
            files.append(ArtifactItem(path=rel, size=stat.st_size, mtime=stat.st_mtime))
    return ArtifactsListResponse(run_id=run_id, files=files)


@router.get("/runs/{run_id}/artifacts/{path:path}")
def get_artifact(run_id: str, path: str) -> FileResponse:
    settings = get_settings()
    run_dir = settings.artifacts_dir / run_id
    safe = (run_dir / path).resolve()
    if not str(safe).startswith(str(run_dir.resolve())):
        raise HTTPException(status_code=403, detail="Forbidden")
    if not safe.exists() or not safe.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(str(safe))
