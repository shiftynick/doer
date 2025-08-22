from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel


class Settings(BaseModel):
    artifacts_dir: Path = Path(os.environ.get("DOER_ARTIFACTS_DIR", ".doer/runs")).resolve()
    allowed_dirs: list[Path] = []
    default_max_concurrency: int = int(os.environ.get("DOER_MAX_CONCURRENCY", "4") or "4")
    default_retry: int = int(os.environ.get("DOER_DEFAULT_RETRY", "0") or "0")
    default_timeout_ms: int = int(os.environ.get("DOER_DEFAULT_TIMEOUT_MS", "0") or "0")
    max_bytes_read_per_run: int | None = None
    max_bytes_write_per_run: int | None = None
    api_auth_token: str | None = os.environ.get("DOER_API_AUTH_TOKEN") or None


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is not None:
        return _settings
    allowed_env = os.environ.get("DOER_ALLOWED_DIRS")
    allowed: list[Path] = []
    if allowed_env:
        for p in allowed_env.split(","):
            p = p.strip()
            if not p:
                continue
            try:
                allowed.append(Path(p).expanduser().resolve())
            except Exception:
                continue
    _settings = Settings(allowed_dirs=allowed)
    _settings.artifacts_dir.mkdir(parents=True, exist_ok=True)
    return _settings


def require_auth(token: str | None) -> None:
    settings = get_settings()
    if settings.api_auth_token:
        if not token or token != f"Bearer {settings.api_auth_token}":
            # Lazy import to avoid bringing FastAPI types globally
            from fastapi import HTTPException

            raise HTTPException(status_code=401, detail="Unauthorized")

