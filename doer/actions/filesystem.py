from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from ..engine.context import RunContext


def action_files_glob(params: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
    dir_path = ctx.resolve_path(params.get("dir", "."))
    include = params.get("include", "**/*")
    exclude = params.get("exclude")

    includes = include if isinstance(include, list) else [include]
    excludes = exclude if isinstance(exclude, list) else [exclude] if exclude else []

    results: set[Path] = set()
    for pat in includes:
        for p in dir_path.glob(pat):
            if p.is_file():
                results.add(p.resolve())
    for pat in excludes:
        for p in dir_path.glob(pat):
            if p.is_file() and p in results:
                results.remove(p)

    paths = [str(p) for p in sorted(results)]
    if ctx.dry_run:
        ctx.record("files.glob", dir=str(dir_path), include=includes, exclude=excludes, count=len(paths))
    return {"paths": paths}


def action_files_read(params: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
    path = ctx.resolve_path(params["path"])  # required
    encoding = params.get("encoding", "utf-8")
    max_bytes = int(params.get("max_bytes", 10 * 1024 * 1024))

    with open(path, "rb") as f:
        data = f.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise ValueError(f"Read exceeds max_bytes: {max_bytes}")
    ctx.track_read(min(len(data), max_bytes))
    if ctx.dry_run:
        ctx.record("files.read", path=str(path), bytes=min(len(data), max_bytes))
    try:
        text = data.decode(encoding)
        return {"text": text}
    except UnicodeDecodeError:
        return {"bytes": data.hex()}


def action_files_write(params: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
    path = ctx.resolve_path(params["path"])  # required
    text = params.get("text")
    bytes_hex = params.get("bytes")
    mode = params.get("mode", "overwrite")
    create_parents = str(params.get("create_parents", "true")).lower() == "true"

    if text is None and bytes_hex is None:
        raise ValueError("files.write requires 'text' or 'bytes'")

    if create_parents:
        path.parent.mkdir(parents=True, exist_ok=True)

    if ctx.dry_run:
        n = len(text.encode("utf-8")) if text is not None else len(bytes.fromhex(bytes_hex))
        ctx.record("files.write", path=str(path), bytes=n, mode=mode)
        ctx.track_write(n)
        return {"written_bytes": n}

    if mode not in ("overwrite", "append"):
        raise ValueError("mode must be overwrite|append")

    if text is not None:
        data = text.encode("utf-8")
    else:
        data = bytes.fromhex(bytes_hex)

    if mode == "append" and path.exists():
        with open(path, "ab") as f:
            f.write(data)
    else:
        tmp = path.with_suffix(path.suffix + ".tmp")
        with open(tmp, "wb") as f:
            f.write(data)
        tmp.replace(path)

    ctx.track_write(len(data))
    return {"written_bytes": len(data)}


def action_files_copy(params: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
    src = ctx.resolve_path(params["src"])  # required
    dst = ctx.resolve_path(params["dst"])  # required
    overwrite = str(params.get("overwrite", "false")).lower() == "true"

    if not src.exists() or not src.is_file():
        raise FileNotFoundError(f"Source not found: {src}")
    if dst.exists() and not overwrite:
        raise FileExistsError(f"Destination exists: {dst}")

    if ctx.dry_run:
        ctx.record("files.copy", src=str(src), dst=str(dst), overwrite=overwrite)
        return {"ok": True}

    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return {"ok": True}


def action_files_move(params: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
    src = ctx.resolve_path(params["src"])  # required
    dst = ctx.resolve_path(params["dst"])  # required
    overwrite = str(params.get("overwrite", "false")).lower() == "true"

    if not src.exists():
        raise FileNotFoundError(f"Source not found: {src}")
    if dst.exists() and not overwrite:
        raise FileExistsError(f"Destination exists: {dst}")

    if ctx.dry_run:
        ctx.record("files.move", src=str(src), dst=str(dst), overwrite=overwrite)
        return {"ok": True}

    dst.parent.mkdir(parents=True, exist_ok=True)
    src.replace(dst)
    return {"ok": True}


def action_files_delete(params: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
    path = ctx.resolve_path(params["path"])  # required
    if ctx.dry_run:
        ctx.record("files.delete", path=str(path))
        return {"ok": True}
    if path.exists():
        path.unlink()
    return {"ok": True}


def action_files_mkdir(params: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
    path = ctx.resolve_path(params["path"])  # required
    parents = str(params.get("parents", "true")).lower() == "true"
    exist_ok = str(params.get("exist_ok", "true")).lower() == "true"
    if ctx.dry_run:
        ctx.record("files.mkdir", path=str(path), parents=parents, exist_ok=exist_ok)
        return {"ok": True}
    path.mkdir(parents=parents, exist_ok=exist_ok)
    return {"ok": True}


ACTION_REGISTRY = {
    "files.glob": action_files_glob,
    "files.read": action_files_read,
    "files.write": action_files_write,
    "files.copy": action_files_copy,
    "files.move": action_files_move,
    "files.delete": action_files_delete,
    "files.mkdir": action_files_mkdir,
}
