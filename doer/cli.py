import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

from .engine.context import RunContext
from .engine.executor import execute_flow
from .engine.parser import parse_flow
from .engine.validator import validate_flow
from .planner.plan import plan_flow


def _load_config_file(path: Path) -> dict:
    try:
        if not path.exists():
            return {}
        text = path.read_text(encoding="utf-8")
        # Try YAML first if available
        try:
            import yaml  # type: ignore

            data = yaml.safe_load(text)
            return data if isinstance(data, dict) else {}
        except Exception:
            pass
        # Fallback: JSON
        try:
            import json

            data = json.loads(text)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}
    except Exception:
        return {}


def _apply_config_env(cfg: dict) -> None:
    # Planner
    model = cfg.get("model")
    if isinstance(model, str) and model:
        os.environ.setdefault("DOER_PLANNER_MODEL", model)
    planner = cfg.get("planner") or {}
    if isinstance(planner, dict):
        attempts = planner.get("max_repair_attempts") or planner.get("attempts")
        if attempts is not None:
            try:
                os.environ.setdefault("DOER_PLANNER_ATTEMPTS", str(int(attempts)))
            except Exception:
                pass
    # Engine defaults
    engine = cfg.get("engine") or {}
    if isinstance(engine, dict):
        if "max_concurrency" in engine:
            try:
                os.environ.setdefault("DOER_MAX_CONCURRENCY", str(int(engine["max_concurrency"])))
            except Exception:
                pass
        if "default_retry" in engine:
            try:
                os.environ.setdefault("DOER_DEFAULT_RETRY", str(int(engine["default_retry"])))
            except Exception:
                pass
        if "default_timeout_ms" in engine:
            try:
                os.environ.setdefault("DOER_DEFAULT_TIMEOUT_MS", str(int(engine["default_timeout_ms"])))
            except Exception:
                pass
    # Sandbox and quotas
    sandbox = cfg.get("sandbox") or {}
    if isinstance(sandbox, dict):
        allowed = sandbox.get("allowed_dirs")
        if isinstance(allowed, list) and allowed:
            try:
                joined = ",".join(str(Path(p).expanduser().resolve()) for p in allowed)
                os.environ.setdefault("DOER_ALLOWED_DIRS", joined)
            except Exception:
                pass
        if sandbox.get("max_bytes_read") is not None:
            try:
                os.environ.setdefault("DOER_MAX_BYTES_READ", str(int(sandbox.get("max_bytes_read"))))
            except Exception:
                pass
        if sandbox.get("max_bytes_write") is not None:
            try:
                os.environ.setdefault("DOER_MAX_BYTES_WRITE", str(int(sandbox.get("max_bytes_write"))))
            except Exception:
                pass


def _maybe_load_config(args: argparse.Namespace) -> None:
    if getattr(args, "no_config", False):
        return
    # Explicit config path
    if getattr(args, "config", None):
        cfg = _load_config_file(Path(args.config).expanduser().resolve())
        if cfg:
            _apply_config_env(cfg)
        return
    # Look for default files
    cwd = Path.cwd()
    for name in ("doer.yml", "doer.yaml", "doer.json"):
        p = cwd / name
        if p.exists():
            cfg = _load_config_file(p)
            if cfg:
                _apply_config_env(cfg)
            return


def _load_env_file(path: Path, override: bool = False) -> None:
    if not path.exists() or not path.is_file():
        return
    try:
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[len("export ") :].strip()
            if "=" not in line:
                continue
            key, _, val = line.partition("=")
            key = key.strip()
            val = val.strip()
            if (val.startswith("'") and val.endswith("'")) or (val.startswith('"') and val.endswith('"')):
                val = val[1:-1]
            if override or key not in os.environ:
                os.environ[key] = val
    except Exception:
        pass


def _maybe_load_env(args: argparse.Namespace) -> None:
    if getattr(args, "no_env", False):
        return
    override = bool(getattr(args, "override_env", False))
    if getattr(args, "env_file", None):
        _load_env_file(Path(args.env_file).expanduser().resolve(), override=override)
        return
    cwd = Path.cwd()
    for name in (".env", ".env.local"):
        _load_env_file(cwd / name, override=override)


def cmd_validate(args: argparse.Namespace) -> int:
    _maybe_load_config(args)
    _maybe_load_env(args)
    xml_path = Path(args.flow).resolve()
    try:
        flow = parse_flow(xml_path)
        issues = validate_flow(flow, xml_path, strict_xsd=bool(args.strict_xsd))
        if issues:
            for msg in issues:
                print(f"[INVALID] {msg}")
            return 2
        print("[OK] Flow is valid.")
        return 0
    except Exception as exc:
        print(f"[ERROR] {exc}")
        return 1


def cmd_run(args: argparse.Namespace) -> int:
    _maybe_load_config(args)
    _maybe_load_env(args)
    xml_path = Path(args.flow).resolve()
    try:
        flow = parse_flow(xml_path)
        issues = validate_flow(flow, xml_path, strict_xsd=bool(args.strict_xsd))
        if issues:
            for msg in issues:
                print(f"[INVALID] {msg}")
            return 2
        allowed_dirs = os.environ.get("DOER_ALLOWED_DIRS")
        if allowed_dirs:
            allowed = [Path(p).resolve() for p in allowed_dirs.split(',') if p.strip()]
        else:
            allowed = [Path.cwd().resolve()]
        artifacts_dir = Path(args.artifacts_dir).resolve() if args.artifacts_dir else None
        # Resolve default max concurrency: CLI flag > env var > 4
        env_maxc = os.environ.get("DOER_MAX_CONCURRENCY")
        try:
            env_maxc_val = int(env_maxc) if env_maxc is not None and str(env_maxc).strip() != "" else None
        except Exception:
            env_maxc_val = None
        chosen_maxc = args.max_concurrency if getattr(args, "max_concurrency", None) is not None else env_maxc_val
        if not chosen_maxc:
            chosen_maxc = 4
        # Resolve default retry/timeout
        env_retry = os.environ.get("DOER_DEFAULT_RETRY") if args.default_retry is None else str(args.default_retry)
        env_timeout = os.environ.get("DOER_DEFAULT_TIMEOUT_MS") if args.default_timeout_ms is None else str(args.default_timeout_ms)
        try:
            env_retry_val = int(env_retry) if env_retry not in (None, "") else 0
        except Exception:
            env_retry_val = 0
        try:
            env_timeout_val = int(env_timeout) if env_timeout not in (None, "") else 0
        except Exception:
            env_timeout_val = 0

        # Per-run byte quotas
        def _as_int(name: str) -> int | None:
            v = os.environ.get(name)
            if v is None or str(v).strip() == "":
                return None
            try:
                return int(v)
            except Exception:
                return None
        max_read = _as_int("DOER_MAX_BYTES_READ")
        max_write = _as_int("DOER_MAX_BYTES_WRITE")
        context = RunContext(
            variables=flow.get("variables", {}).copy(),
            dry_run=bool(args.dry_run),
            allowed_dirs=allowed,
            artifacts_dir=artifacts_dir,
            default_max_concurrency=int(chosen_maxc),
            default_retry=env_retry_val,
            default_timeout_ms=env_timeout_val,
            max_bytes_read_per_run=max_read,
            max_bytes_write_per_run=max_write,
        )
        # Resume support: reuse latest run directory if requested
        if args.resume:
            try:
                # Find latest run dir under artifacts and set run_id so executor uses it
                if artifacts_dir and artifacts_dir.exists():
                    run_dirs = [d for d in artifacts_dir.iterdir() if d.is_dir() and (d / "events.jsonl").exists()]
                    if run_dirs:
                        latest = max(run_dirs, key=lambda d: (d / "events.jsonl").stat().st_mtime)
                        context.run_id = latest.name
            except Exception:
                pass
        execute_flow(flow, context)
        if context.dry_run and context.dry_run_events:
            print("-- Dry-run plan --")
            for ev in context.dry_run_events:
                items = ", ".join(f"{k}={v}" for k, v in ev.items() if k != "type")
                print(f"{ev['type']}: {items}")
        return 0
    except Exception as exc:
        print(f"[ERROR] {exc}")
        return 1


def cmd_plan(args: argparse.Namespace) -> int:
    _maybe_load_config(args)
    _maybe_load_env(args)
    # Allow config/env to override defaults when CLI left as default
    model = args.model
    if (not getattr(args, "model", None)) or model == "anthropic/claude-3.5-sonnet:beta":
        model = os.environ.get("DOER_PLANNER_MODEL", model)
    attempts = args.attempts
    try:
        if attempts == 2:
            attempts = int(os.environ.get("DOER_PLANNER_ATTEMPTS", attempts))
    except Exception:
        pass
    xml = plan_flow(
        args.task,
        model=model,
        name=args.name,
        attempts=attempts,
        temperature=float(args.temperature),
        max_tokens=int(args.max_tokens),
    )
    if args.out:
        out = Path(args.out).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(xml, encoding="utf-8")
        print(str(out))
    else:
        print(xml)
    return 0


def _find_latest_events(artifacts_dir: Path) -> Path:
    if not artifacts_dir.exists():
        raise FileNotFoundError(f"Artifacts dir not found: {artifacts_dir}")
    candidates = []
    for child in artifacts_dir.iterdir():
        if child.is_dir():
            f = child / "events.jsonl"
            if f.exists():
                candidates.append((f.stat().st_mtime, f))
    if not candidates:
        raise FileNotFoundError("No events.jsonl files found in artifacts dir")
    candidates.sort(key=lambda t: t[0], reverse=True)
    return candidates[0][1]


def _resolve_events_path(args: argparse.Namespace) -> Path:
    if args.path:
        p = Path(args.path).resolve()
        if p.is_dir():
            f = p / "events.jsonl"
            if f.exists():
                return f
            for child in p.glob("**/events.jsonl"):
                return child
            raise FileNotFoundError("events.jsonl not found in directory")
        return p
    if not args.artifacts_dir:
        raise ValueError("Provide either --path or --artifacts-dir")
    return _find_latest_events(Path(args.artifacts_dir).resolve())


def _format_event(rec: dict) -> str:
    ts = rec.get("ts")
    ts_iso = datetime.fromtimestamp(ts).isoformat(timespec="seconds") if isinstance(ts, (int, float)) else ""
    et = rec.get("type", "event")
    if et == "step_start":
        return f"{ts_iso} step_start action={rec.get('action')} attempt={rec.get('attempt')}"
    if et == "step_end":
        status = rec.get("status")
        msg = f"{ts_iso} step_end action={rec.get('action')} status={status}"
        if status == "error":
            msg += f" error={rec.get('error')}"
        else:
            msg += f" elapsed_ms={rec.get('elapsed_ms')}"
        return msg
    if et == "run_start":
        return f"{ts_iso} run_start run_id={rec.get('run_id')} name={rec.get('name')}"
    if et == "run_end":
        return f"{ts_iso} run_end status={rec.get('status')} error={rec.get('error', '')}"
    return f"{ts_iso} {et} {rec}"


def cmd_events(args: argparse.Namespace) -> int:
    try:
        f = _resolve_events_path(args)
        lines = f.read_text(encoding="utf-8").splitlines()
        if args.tail and args.tail > 0:
            lines = lines[-args.tail:]
        for line in lines:
            if args.raw:
                print(line)
                continue
            try:
                import json

                rec = json.loads(line)
                print(_format_event(rec))
            except Exception:
                print(line)
        return 0
    except Exception as exc:
        print(f"[ERROR] {exc}")
        return 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="doer")
    sub = p.add_subparsers(dest="command", required=True)

    pv = sub.add_parser("validate", help="Validate a DoerFlow XML file")
    pv.add_argument("flow", help="Path to XML flow file")
    pv.add_argument("--config", help="Path to config file (YAML/JSON)")
    pv.add_argument("--no-config", action="store_true", help="Do not load config files automatically")
    pv.add_argument("--strict-xsd", action="store_true", help="Validate against XSD if available")
    pv.add_argument("--env-file", help="Path to .env file to load", default=None)
    pv.add_argument("--no-env", action="store_true", help="Do not load .env files automatically")
    pv.add_argument("--override-env", action="store_true", help="Allow .env to override existing env vars")
    pv.set_defaults(func=cmd_validate)

    pr = sub.add_parser("run", help="Run a DoerFlow XML file")
    pr.add_argument("flow", help="Path to XML flow file")
    pr.add_argument("--config", help="Path to config file (YAML/JSON)")
    pr.add_argument("--no-config", action="store_true", help="Do not load config files automatically")
    pr.add_argument("--dry-run", action="store_true", help="Validate and resolve without side-effects")
    pr.add_argument("--resume", action="store_true", help="Resume from last checkpoints in the run directory (requires --artifacts-dir)")
    pr.add_argument("--strict-xsd", action="store_true", help="Validate against XSD if available")
    pr.add_argument("--artifacts-dir", help="Directory for run logs/artifacts (enables event logging)")
    pr.add_argument("--max-concurrency", type=int, default=None, help="Default max concurrency for parallel/foreach when not specified (falls back to DOER_MAX_CONCURRENCY or 4)")  # noqa: E501
    pr.add_argument("--default-retry", type=int, default=None, help="Default retries for steps without explicit retry (falls back to DOER_DEFAULT_RETRY or 0)")  # noqa: E501
    pr.add_argument("--default-timeout-ms", type=int, default=None, help="Default timeout for steps without explicit timeout_ms (falls back to DOER_DEFAULT_TIMEOUT_MS or 0)")  # noqa: E501
    pr.add_argument("--env-file", help="Path to .env file to load", default=None)
    pr.add_argument("--no-env", action="store_true", help="Do not load .env files automatically")
    pr.add_argument("--override-env", action="store_true", help="Allow .env to override existing env vars")
    pr.set_defaults(func=cmd_run)

    pp = sub.add_parser("plan", help="Generate a DoerFlow XML from a task description via OpenRouter")
    pp.add_argument("task", help="Task description to plan")
    pp.add_argument("--config", help="Path to config file (YAML/JSON)")
    pp.add_argument("--no-config", action="store_true", help="Do not load config files automatically")
    pp.add_argument("--model", default="anthropic/claude-3.5-sonnet:beta", help="Model to use")
    pp.add_argument("--name", default="planned_flow", help="Name to set on the flow if missing")
    pp.add_argument("--attempts", type=int, default=2, help="Auto-repair attempts on invalid XML")
    pp.add_argument("--temperature", type=float, default=0.1, help="Planner completion temperature")
    pp.add_argument("--max-tokens", type=int, default=1200, help="Planner completion max tokens")
    pp.add_argument("--out", help="Write XML to file instead of stdout")
    pp.add_argument("--env-file", help="Path to .env file to load", default=None)
    pp.add_argument("--no-env", action="store_true", help="Do not load .env files automatically")
    pp.add_argument("--override-env", action="store_true", help="Allow .env to override existing env vars")
    pp.set_defaults(func=cmd_plan)

    pe = sub.add_parser("events", help="Show run events from an events.jsonl file or artifacts dir")
    pe.add_argument("--path", help="Path to events.jsonl or a run directory", default=None)
    pe.add_argument("--artifacts-dir", help="Artifacts directory (used when --path not provided)")
    pe.add_argument("--tail", type=int, default=0, help="Show only the last N events")
    pe.add_argument("--raw", action="store_true", help="Output raw JSON lines")
    pe.set_defaults(func=cmd_events)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
