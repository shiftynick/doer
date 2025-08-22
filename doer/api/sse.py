from __future__ import annotations

import json
import time
from collections.abc import Generator
from pathlib import Path


def sse_tail_events(
    events_path: Path,
    poll_interval: float = 0.5,
    tail: int | None = None,
) -> Generator[bytes, None, None]:
    """Yield Server-Sent Events frames by tailing a JSONL events file.

    Sends `event: message` frames containing the raw event JSON.
    Stops after emitting `run_end` or when file missing and no frames left.
    """
    sent = 0
    # Initial dump
    if events_path.exists():
        lines = events_path.read_text(encoding="utf-8").splitlines()
        if tail and tail > 0:
            lines = lines[-tail:]
        for line in lines:
            try:
                json.loads(line)
            except Exception:
                continue
            yield b"event: message\n"
            yield f"data: {line}\n\n".encode()
            sent += 1
            try:
                rec = json.loads(line)
                if rec.get("type") == "run_end":
                    return
            except Exception:
                pass

    # Follow
    last_size = events_path.stat().st_size if events_path.exists() else 0
    while True:
        if not events_path.exists():
            time.sleep(poll_interval)
            continue
        size = events_path.stat().st_size
        if size < last_size:
            # Rotated/truncated: reset
            last_size = 0
        if size > last_size:
            with open(events_path, encoding="utf-8") as f:
                f.seek(last_size)
                chunk = f.read()
                last_size = size
            for line in chunk.splitlines():
                try:
                    json.loads(line)
                except Exception:
                    continue
                yield b"event: message\n"
                yield f"data: {line}\n\n".encode()
                sent += 1
                try:
                    rec = json.loads(line)
                    if rec.get("type") == "run_end":
                        return
                except Exception:
                    pass
        time.sleep(poll_interval)

