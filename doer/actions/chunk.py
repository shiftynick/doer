from __future__ import annotations

from typing import Any

from ..engine.context import RunContext


def _chunk_text(text: str, chunk_size: int, overlap: int) -> list[tuple[int, int, str]]:
    chunks: list[tuple[int, int, str]] = []
    if chunk_size <= 0:
        chunk_size = len(text) or 1
    if overlap < 0:
        overlap = 0
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunks.append((start, end, text[start:end]))
        if end == len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def action_loop_chunk_files(params: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
    paths = params.get("paths")
    if not isinstance(paths, list) or not paths:
        raise ValueError("loop.chunk_files requires 'paths' as a non-empty list")
    chunk_size = int(params.get("chunk_size", 1000))
    overlap = int(params.get("overlap", 0))
    encoding = params.get("encoding", "utf-8")
    max_bytes = int(params.get("max_bytes", 2 * 1024 * 1024))

    results: list[dict[str, Any]] = []
    total_chunks = 0
    for path in paths:
        p = ctx.resolve_path(path)
        with open(p, "rb") as f:
            data = f.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise ValueError(f"Read exceeds max_bytes: {max_bytes}")
        ctx.track_read(min(len(data), max_bytes))
        try:
            text = data.decode(encoding)
        except UnicodeDecodeError:
            # skip binary files in v1
            continue
        parts = _chunk_text(text, chunk_size, overlap)
        for idx, (start, end, chunk_text) in enumerate(parts):
            results.append({
                "path": str(p),
                "index": idx,
                "start": start,
                "end": end,
                "text": chunk_text,
            })
        total_chunks += len(parts)

    if ctx.dry_run:
        ctx.record("loop.chunk_files", files=len(paths), chunks=total_chunks, chunk_size=chunk_size, overlap=overlap)

    return {"chunks": results}


ACTION_REGISTRY = {
    "loop.chunk_files": action_loop_chunk_files,
}
