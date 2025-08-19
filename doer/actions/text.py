from __future__ import annotations

import re
from typing import Any

from ..engine.context import RunContext


def action_text_split(params: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
    text = params.get("text")
    if not isinstance(text, str):
        raise ValueError("text.split requires 'text' string param")
    by = params.get("by")
    if not isinstance(by, str):
        raise ValueError("text.split requires 'by' string param")
    max_chunks = params.get("max_chunks")
    if by.startswith("re:"):
        pattern = re.compile(by[3:])
        chunks = pattern.split(text)
    else:
        chunks = text.split(by)
    if isinstance(max_chunks, int) and max_chunks > 0:
        chunks = chunks[:max_chunks]
    return {"chunks": chunks}


ACTION_REGISTRY = {
    "text.split": action_text_split,
}
