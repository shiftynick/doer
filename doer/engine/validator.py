from __future__ import annotations

from pathlib import Path
from typing import Any

from ..actions.specs import ACTIONS

try:
    import xmlschema  # type: ignore
except Exception:  # pragma: no cover - optional dep
    xmlschema = None  # type: ignore

_SCHEMA_CACHE = None


_SPEC_BY_NAME = {a["name"]: a for a in ACTIONS}


def _get_schema() -> Any | None:
    global _SCHEMA_CACHE
    if _SCHEMA_CACHE is not None:
        return _SCHEMA_CACHE
    if xmlschema is None:
        return None
    xsd_path = Path(__file__).parent / "xml_schema" / "doerflow-v1.xsd"
    if not xsd_path.exists():
        return None
    try:
        _SCHEMA_CACHE = xmlschema.XMLSchema(str(xsd_path))  # type: ignore[attr-defined]
    except Exception:
        _SCHEMA_CACHE = None
    return _SCHEMA_CACHE


def validate_flow(flow: dict[str, Any], source_path: Path | None = None, strict_xsd: bool = False) -> list[str]:
    issues: list[str] = []

    # Optional XSD validation if requested and possible
    if strict_xsd and source_path is not None:
        schema = _get_schema()
        if schema is None:
            issues.append("XSD validator unavailable (install 'xmlschema' or ensure XSD file exists)")
        else:
            try:
                schema.validate(str(source_path))  # type: ignore[union-attr]
            except Exception as exc:
                issues.append(f"XSD validation failed: {exc}")

    if not flow.get("version"):
        issues.append("flow@version is required")
    if not flow.get("name"):
        issues.append("flow@name is required")

    steps = flow.get("steps", [])
    if not isinstance(steps, list) or not steps:
        issues.append("<steps> must contain at least one step or control block")
    else:
        for idx, step in enumerate(steps):
            _validate_step_like(step, issues, path=f"steps[{idx}]")

    return issues


def _validate_step_like(node: dict[str, Any], issues: list[str], path: str) -> None:
    ntype = node.get("type")
    if ntype == "step":
        _validate_step(node, issues, path)
        return
    if ntype == "sequence":
        children = node.get("children", [])
        if not isinstance(children, list) or not children:
            issues.append(f"{path}.sequence must have children")
        for i, c in enumerate(children):
            _validate_step_like(c, issues, path=f"{path}.sequence[{i}]")
        return
    if ntype == "foreach":
        if not isinstance(node.get("items"), str) or not node.get("items"):
            issues.append(f"{path}.foreach requires items attribute")
        if not isinstance(node.get("as"), str) or not node.get("as"):
            issues.append(f"{path}.foreach requires as attribute")
        children = node.get("children", [])
        if not children:
            issues.append(f"{path}.foreach must have children")
        for i, c in enumerate(children):
            _validate_step_like(c, issues, path=f"{path}.foreach[{i}]")
        return
    if ntype == "if":
        if not isinstance(node.get("test"), str) or not node.get("test"):
            issues.append(f"{path}.if requires test attribute")
        for i, c in enumerate(node.get("then", [])):
            _validate_step_like(c, issues, path=f"{path}.if.then[{i}]")
        for i, c in enumerate(node.get("else", [])):
            _validate_step_like(c, issues, path=f"{path}.if.else[{i}]")
        return
    if ntype == "parallel":
        children = node.get("children", [])
        if not children:
            issues.append(f"{path}.parallel must have children")
        for i, c in enumerate(children):
            _validate_step_like(c, issues, path=f"{path}.parallel[{i}]")
        return
    issues.append(f"{path}: unsupported control type: {ntype}")


def _validate_step(step: dict[str, Any], issues: list[str], path: str) -> None:
    # Basic attributes
    if not step.get("id"):
        issues.append(f"{path}: step@id is required")
    if not step.get("name"):
        issues.append(f"{path}: step@name is required")
    action = step.get("action")
    if not action or not isinstance(action, str):
        issues.append(f"{path}: <step> requires an action")
        return
    assigns = step.get("assign", [])
    if not isinstance(assigns, list):
        issues.append(f"{path}: assign must be a list if present")

    # Verify action exists in catalog
    spec = _SPEC_BY_NAME.get(action)
    if spec is None:
        issues.append(f"{path}: unknown action '{action}'")
        return

    params = step.get("params", {})
    if not isinstance(params, dict):
        issues.append(f"{path}: params must be an object")
        params = {}

    # Required params check (flat keys only for v1)
    for pname, pdesc in spec.get("params", {}).items():
        if pdesc.get("required") and pname not in params:
            issues.append(f"{path}: missing required param '{pname}' for action '{action}'")


# Runtime parameter validation & normalization

def normalize_params(action: str, params: dict[str, Any]) -> dict[str, Any]:
    spec = _SPEC_BY_NAME.get(action)
    if not spec:
        return params
    normalized: dict[str, Any] = {}
    for pname, pdesc in spec.get("params", {}).items():
        if pname in params:
            value = params[pname]
        else:
            if "default" in pdesc:
                value = pdesc["default"]
            else:
                continue
        ptype = str(pdesc.get("type", "string"))
        normalized[pname] = _coerce_type(value, ptype)
    # keep extras as-is
    for k, v in params.items():
        if k not in normalized:
            normalized[k] = v
    return normalized


def _coerce_type(value: Any, ptype: str) -> Any:
    try:
        if ptype in ("string", "path", "hex", "regex"):
            return str(value)
        if ptype in ("integer",):
            return int(value)
        if ptype in ("number",):
            return float(value)
        if ptype in ("boolean",):
            if isinstance(value, bool):
                return value
            s = str(value).strip().lower()
            return s in ("1", "true", "yes", "on")
        if ptype.startswith("array"):
            if isinstance(value, list):
                return value
            if isinstance(value, dict) and "item" in value:
                items = value["item"]
                if isinstance(items, list):
                    return items
                return [items]
            return [value]
        # string|array fallback
        if "|" in ptype and "array" in ptype:
            if isinstance(value, list):
                return value
            if isinstance(value, dict) and "item" in value:
                items = value["item"]
                return items if isinstance(items, list) else [items]
            return value
        return value
    except Exception:
        return value
