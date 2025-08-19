from __future__ import annotations

import re
from typing import Any

_VAR_RE = re.compile(r"\$\{([a-zA-Z_][a-zA-Z0-9_\.\-]*)\}")


def interpolate(value: Any, variables: dict[str, Any]) -> Any:
    if isinstance(value, str):
        return _interpolate_string(value, variables)
    if isinstance(value, dict):
        return {k: interpolate(v, variables) for k, v in value.items()}
    if isinstance(value, list):
        return [interpolate(v, variables) for v in value]
    return value


def _interpolate_string(s: str, variables: dict[str, Any]) -> str:
    def repl(m: re.Match[str]) -> str:
        expr = m.group(1)
        parts = expr.split(".")
        cur: Any = variables
        for part in parts:
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            elif isinstance(cur, list) and part.isdigit():
                idx = int(part)
                try:
                    cur = cur[idx]
                except IndexError as e:
                    raise KeyError(f"Index out of range in variable expression: {expr}") from e
            else:
                raise KeyError(f"Undefined variable expression: {expr}")
        return str(cur)

    return _VAR_RE.sub(repl, s)
