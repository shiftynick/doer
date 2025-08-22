from __future__ import annotations

from fastapi import APIRouter

from ..config import get_settings
from ..models import ConfigResponse

router = APIRouter()


@router.get("/config", response_model=ConfigResponse)
def get_config() -> ConfigResponse:
    s = get_settings()
    return ConfigResponse(
        artifacts_dir=str(s.artifacts_dir),
        allowed_dirs=[str(p) for p in s.allowed_dirs],
        default_max_concurrency=s.default_max_concurrency,
        default_retry=s.default_retry,
        default_timeout_ms=s.default_timeout_ms,
        max_bytes_read_per_run=s.max_bytes_read_per_run,
        max_bytes_write_per_run=s.max_bytes_write_per_run,
    )


