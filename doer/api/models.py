from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field


class PlanRequest(BaseModel):
    task: str
    model: str | None = None
    attempts: int | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    name: str | None = None


class PlanResponse(BaseModel):
    xml: str


class ValidateRequest(BaseModel):
    xml: str
    strict_xsd: bool | None = None


class ValidateResponse(BaseModel):
    issues: list[str]


class RunRequest(BaseModel):
    xml: str
    dry_run: bool | None = None
    artifacts_dir: Path | None = None
    allowed_dirs: list[Path] | None = None
    max_concurrency: int | None = None
    default_retry: int | None = None
    default_timeout_ms: int | None = None
    max_bytes_read_per_run: int | None = None
    max_bytes_write_per_run: int | None = None
    run_id: str | None = None


class RunResponse(BaseModel):
    run_id: str
    status: str = Field("accepted")


class RunSummary(BaseModel):
    run_id: str
    name: str | None = None
    status: str
    started_at: float | None = None
    ended_at: float | None = None
    last_event_ts: float | None = None
    num_events: int = 0


class RunsResponse(BaseModel):
    runs: list[RunSummary]
    total: int


class ConfigResponse(BaseModel):
    artifacts_dir: str
    allowed_dirs: list[str]
    default_max_concurrency: int
    default_retry: int
    default_timeout_ms: int
    max_bytes_read_per_run: int | None = None
    max_bytes_write_per_run: int | None = None


class ResumeRequest(BaseModel):
    xml: str | None = None


class ArtifactItem(BaseModel):
    path: str
    size: int
    mtime: float


class ArtifactsListResponse(BaseModel):
    run_id: str
    files: list[ArtifactItem]

