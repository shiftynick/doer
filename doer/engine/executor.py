from __future__ import annotations

import json
import re
import time
import uuid
from collections.abc import Callable
from concurrent.futures import FIRST_EXCEPTION, ThreadPoolExecutor, wait
from pathlib import Path
from typing import Any

from ..actions.chunk import ACTION_REGISTRY as CHUNK_ACTIONS
from ..actions.filesystem import ACTION_REGISTRY as FS_ACTIONS
from ..actions.llm import ACTION_REGISTRY as LLM_ACTIONS
from ..actions.text import ACTION_REGISTRY as TEXT_ACTIONS
from ..actions.todo import ACTION_REGISTRY as TODO_ACTIONS
from .context import RunContext
from .interpolate import interpolate
from .logger import EventLogger
from .validator import normalize_params

ACTION_REGISTRY: dict[str, Callable[[dict[str, Any], RunContext], dict[str, Any]]] = {}
ACTION_REGISTRY.update(FS_ACTIONS)
ACTION_REGISTRY.update(CHUNK_ACTIONS)
ACTION_REGISTRY.update(TODO_ACTIONS)
ACTION_REGISTRY.update(LLM_ACTIONS)
ACTION_REGISTRY.update(TEXT_ACTIONS)

_RAW_EXPR_RE = re.compile(r"^\s*\$\{([a-zA-Z_][a-zA-Z0-9_\.\-]*)\}\s*$")


def execute_flow(flow: dict[str, Any], context: RunContext) -> None:
    run_id = context.run_id or str(uuid.uuid4())
    context.run_id = run_id
    logger = None
    if context.artifacts_dir:
        events = Path(context.artifacts_dir) / run_id / "events.jsonl"
        logger = EventLogger(events)
        logger.log("run_start", run_id=run_id, name=flow.get("name"))
        # Attempt to load checkpoints for resume
        ckpt_path = events.parent / "checkpoints.json"
        if ckpt_path.exists():
            try:
                data = json.loads(ckpt_path.read_text(encoding="utf-8"))
                done = data.get("completed", [])
                if isinstance(done, list):
                    context.completed_steps = set(str(x) for x in done)
            except Exception:
                pass
    try:
        for node in flow.get("steps", []):
            _execute_node(node, context, logger)
        if logger:
            logger.log("run_end", run_id=run_id, status="ok")
        if context.dry_run and context.artifacts_dir and context.dry_run_events:
            run_dir = Path(context.artifacts_dir) / run_id
            run_dir.mkdir(parents=True, exist_ok=True)
            # Detailed events JSON
            plan_path = run_dir / "dry_run_plan.json"
            plan_path.write_text(json.dumps(context.dry_run_events, indent=2), encoding="utf-8")
            # Human-friendly summary
            summary = _summarize_dry_run(context.dry_run_events)
            (run_dir / "dry_run_summary.txt").write_text(summary, encoding="utf-8")
    except Exception as exc:
        if logger:
            logger.log("run_end", run_id=run_id, status="error", error=str(exc))
        raise


def _execute_node(node: dict[str, Any], context: RunContext, logger: EventLogger | None = None) -> None:
    ntype = node.get("type")
    if ntype == "sequence":
        for child in node.get("children", []):
            _execute_node(child, context, logger)
        return
    if ntype == "parallel":
        _exec_parallel(node, context, logger)
        return
    if ntype == "foreach":
        _exec_foreach(node, context, logger)
        return
    if ntype == "if":
        _exec_if(node, context, logger)
        return
    if ntype == "switch":
        _exec_switch(node, context, logger)
        return
    if ntype == "step":
        _execute_step(node, context, logger)
        return
    raise ValueError(f"Unsupported node type: {ntype}")


def _summarize_dry_run(events: list[dict[str, Any]]) -> str:
    total = len(events)
    files_reads = sum(1 for e in events if e.get("type") == "files.read")
    files_writes = [e for e in events if e.get("type") == "files.write"]
    write_bytes = sum(int(e.get("bytes", 0)) for e in files_writes)
    globs = [e for e in events if e.get("type") == "files.glob"]
    glob_count = sum(int(e.get("count", 0)) for e in globs)
    llm_calls = [e for e in events if e.get("type") == "llm.generate"]
    est_tokens = sum(int(e.get("estimated_prompt_tokens", 0)) + int(e.get("max_tokens", 0)) for e in llm_calls)
    # Naive cost estimate: tokens/1k * $rate. This is a placeholder map.
    # Rates can vary per model/version; this is best-effort for planning only.
    model_rates: dict[str, float] = {
        # common placeholders; users should adjust or extend as needed
        "openai/gpt-4o-mini": 0.15,  # $/1k tokens (approx total)
        "anthropic/claude-3.5-sonnet:beta": 0.60,
    }
    
    def rate_for(model: str) -> float:
        return model_rates.get(model, 0.20)
    est_cost = 0.0
    for e in llm_calls:
        model = str(e.get("model", ""))
        tokens = int(e.get("estimated_prompt_tokens", 0)) + int(e.get("max_tokens", 0))
        est_cost += (tokens / 1000.0) * rate_for(model)
    lines = [
        f"events: {total}",
        f"files.read: {files_reads}",
        f"files.write: {len(files_writes)} (bytes ~{write_bytes})",
        f"files.glob matches: {glob_count}",
        f"llm.generate calls: {len(llm_calls)} (est. tokens ~{est_tokens}, est. cost ~${est_cost:.2f})",
    ]
    return "\n".join(lines)


def _exec_parallel(node: dict[str, Any], context: RunContext, logger: EventLogger | None) -> None:
    max_conc = int(node.get("max_concurrency") or 0) or int(getattr(context, "default_max_concurrency", 4) or 4)
    children = node.get("children", [])
    with ThreadPoolExecutor(max_workers=max_conc) as pool:
        futs = [pool.submit(_execute_node, c, context, logger) for c in children]
        done, not_done = wait(futs, return_when=FIRST_EXCEPTION)
        for f in done:
            exc = f.exception()
            if exc:
                raise exc
        for f in not_done:
            f.result()


def _exec_foreach(node: dict[str, Any], context: RunContext, logger: EventLogger | None) -> None:
    items_expr = node.get("items")
    items_val = _resolve_raw(items_expr, context.variables)
    if items_val is None:
        items_val = interpolate(items_expr, context.variables)
    items = _resolve_items(items_val, context)

    as_var = node.get("as", "item")
    mode = node.get("mode", "serial")
    max_conc = int(node.get("max_concurrency") or 0) or int(getattr(context, "default_max_concurrency", 4) or 4)
    children = node.get("children", [])

    def run_one(item: Any) -> None:
        old = context.variables.get(as_var)
        context.set_var(as_var, item)
        try:
            for c in children:
                _execute_node(c, context, logger)
        finally:
            if old is None and as_var in context.variables:
                context.variables.pop(as_var, None)
            else:
                context.set_var(as_var, old)

    if mode == "serial":
        for it in items:
            run_one(it)
    elif mode == "parallel":
        with ThreadPoolExecutor(max_workers=max_conc) as pool:
            futs = [pool.submit(run_one, it) for it in items]
            for f in futs:
                f.result()
    else:
        raise ValueError("foreach mode must be serial|parallel")


def _exec_if(node: dict[str, Any], context: RunContext, logger: EventLogger | None) -> None:
    test = node.get("test", "")
    branch = "then" if _eval_bool(test, context.variables) else "else"
    for c in node.get(branch, []):
        _execute_node(c, context, logger)


def _exec_switch(node: dict[str, Any], context: RunContext, logger: EventLogger | None) -> None:
    expr = node.get("expr", "")
    val = interpolate(expr, context.variables)
    val_str = str(val)
    matched = False
    for case in node.get("cases", []):
        if str(case.get("value", "")) == val_str:
            matched = True
            for c in case.get("children", []):
                _execute_node(c, context, logger)
            break
    if not matched:
        for c in node.get("default", []):
            _execute_node(c, context, logger)


def _step_key(step: dict[str, Any]) -> str:
    sid = str(step.get("id") or "")
    name = str(step.get("name") or "")
    action = str(step.get("action") or "")
    return f"{sid}|{name}|{action}"


def _execute_step(step: dict[str, Any], context: RunContext, logger: EventLogger | None) -> None:
    # Resume: skip if already completed
    key = _step_key(step)
    if key and key in context.completed_steps:
        return
    action_name = step["action"]
    action_fn = ACTION_REGISTRY.get(action_name)
    if not action_fn:
        raise ValueError(f"Unknown action: {action_name}")

    # Interpolate, then normalize/coerce types/defaults
    params = interpolate(step.get("params", {}), context.variables)
    params = normalize_params(action_name, params)

    retries = int(step.get("retry") or int(getattr(context, "default_retry", 0) or 0))
    timeout_ms = int(step.get("timeout_ms") or int(getattr(context, "default_timeout_ms", 0) or 0))
    on_error = step.get("on_error", "fail")
    capture_error_to = step.get("capture_error_to")

    attempt = 0
    while True:
        attempt += 1
        start = time.time()
        if logger:
            logger.log("step_start", action=action_name, params=_safe_preview(params), attempt=attempt)
        try:
            result = action_fn(params, context)
            elapsed_ms = (time.time() - start) * 1000
            if timeout_ms > 0 and elapsed_ms > timeout_ms:
                raise TimeoutError(f"step timeout exceeded: {timeout_ms}ms")
            for assign in step.get("assign", []):
                var = assign["var"]
                src = assign["from"]
                value = _extract_from(result, src)
                context.set_var(var, value)
            # Extra observability for LLM calls
            if logger and action_name == "llm.generate":
                usage = None
                try:
                    if isinstance(result, dict):
                        usage = result.get("usage")
                except Exception:
                    usage = None
                logger.log(
                    "llm_usage",
                    model=str(params.get("model", "")),
                    has_usage=bool(usage),
                    usage=usage,
                )
            if logger:
                logger.log("step_end", action=action_name, status="ok", elapsed_ms=int(elapsed_ms))
            # Record checkpoint
            if logger:
                try:
                    ckpt = {"completed": sorted(list(context.completed_steps | {key}))}
                    ckpt_path = logger.events_path.parent / "checkpoints.json"
                    ckpt_path.parent.mkdir(parents=True, exist_ok=True)
                    ckpt_path.write_text(json.dumps(ckpt, ensure_ascii=False, indent=2), encoding="utf-8")
                    context.completed_steps.add(key)
                except Exception:
                    pass
            return
        except Exception as exc:
            if logger:
                logger.log("step_end", action=action_name, status="error", error=str(exc))
            if attempt <= retries:
                time.sleep(min(0.1 * attempt, 1.0))
                continue
            if on_error in ("continue", "skip"):
                if capture_error_to:
                    context.set_var(str(capture_error_to), str(exc))
                return
            raise


def _extract_from(obj: Any, path: str) -> Any:
    if not path.startswith("result"):
        raise ValueError("assign 'from' must start with 'result'")
    parts = path.split(".")
    cur: Any = obj
    for part in parts[1:]:
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            raise KeyError(f"assign path not found: {path}")
    return cur


def _resolve_items(items_val: Any, context: RunContext) -> list[Any]:
    if isinstance(items_val, list):
        return items_val
    if isinstance(items_val, str):
        s = items_val.strip()
        if s.startswith("[") and s.endswith("]"):
            inner = s[1:-1].strip()
            if not inner:
                return []
            parts = [p.strip().strip('"\'') for p in inner.split(",")]
            return parts
        if s:
            return [s]
    raise ValueError("foreach items must resolve to a list or array literal")


def _resolve_raw(expr: Any, variables: dict[str, Any]) -> Any | None:
    if not isinstance(expr, str):
        return None
    m = _RAW_EXPR_RE.match(expr)
    if not m:
        return None
    path = m.group(1)
    parts = path.split(".")
    cur: Any = variables
    for part in parts:
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def _eval_bool(expr: str, variables: dict[str, Any]) -> bool:
    val = interpolate(expr, variables)
    if isinstance(val, str):
        s = val.strip().lower()
        if s in ("true", "yes", "1"):
            return True
        if s in ("false", "no", "0", ""):
            return False
        return True
    return bool(val)


def _safe_preview(params: dict[str, Any]) -> dict[str, Any]:
    preview = {}
    for k, v in params.items():
        if any(s in k.lower() for s in ("secret", "key", "token")):
            preview[k] = "***"
        else:
            preview[k] = v if isinstance(v, int | float | bool) else str(v)[:200]
    return preview
