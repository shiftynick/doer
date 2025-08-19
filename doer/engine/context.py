from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class RunContext:
    variables: dict[str, Any] = field(default_factory=dict)
    dry_run: bool = False
    allowed_dirs: list[Path] = field(default_factory=list)
    artifacts_dir: Path | None = None
    dry_run_events: list[dict[str, Any]] = field(default_factory=list)
    run_id: str | None = None
    default_max_concurrency: int = 4
    # Defaults applied when step omits them
    default_retry: int = 0
    default_timeout_ms: int = 0
    # Per-run quotas (bytes). None/0 means unlimited
    max_bytes_read_per_run: int | None = None
    max_bytes_write_per_run: int | None = None
    # Accounting counters
    bytes_read_so_far: int = 0
    bytes_written_so_far: int = 0
    # Checkpoint/resume
    completed_steps: set[str] = field(default_factory=set)

    def resolve_path(self, path: str | Path) -> Path:
        p = Path(path).expanduser().resolve()
        if not self._is_allowed(p):
            raise PermissionError(f"Path not allowed by sandbox: {p}")
        return p

    def _is_allowed(self, p: Path) -> bool:
        if not self.allowed_dirs:
            return True
        for base in self.allowed_dirs:
            try:
                p.relative_to(base)
                return True
            except ValueError:
                continue
        return False

    def get_var(self, name: str, default: Any | None = None) -> Any:
        return self.variables.get(name, default)

    def set_var(self, name: str, value: Any) -> None:
        self.variables[name] = value

    def record(self, event_type: str, **fields: Any) -> None:
        if self.dry_run:
            self.dry_run_events.append({"type": event_type, **fields})

    def track_read(self, num_bytes: int) -> None:
        if num_bytes <= 0:
            return
        self.bytes_read_so_far += int(num_bytes)
        limit = self.max_bytes_read_per_run
        if isinstance(limit, int) and limit > 0 and self.bytes_read_so_far > limit:
            raise ValueError(f"Per-run read bytes quota exceeded: {self.bytes_read_so_far} > {limit}")

    def track_write(self, num_bytes: int) -> None:
        if num_bytes <= 0:
            return
        self.bytes_written_so_far += int(num_bytes)
        limit = self.max_bytes_write_per_run
        if isinstance(limit, int) and limit > 0 and self.bytes_written_so_far > limit:
            raise ValueError(f"Per-run write bytes quota exceeded: {self.bytes_written_so_far} > {limit}")
