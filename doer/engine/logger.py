from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class EventLogger:
    events_path: Path

    def log(self, event_type: str, **fields: Any) -> None:
        rec = {
            "ts": time.time(),
            "type": event_type,
            **fields,
        }
        self.events_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.events_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
