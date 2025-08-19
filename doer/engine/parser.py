from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

# Internal representation is a nested dict/list structure usable by executor.
# Supports: step, sequence, foreach, if, parallel, switch (v1)


def parse_flow(xml_path: Path) -> dict[str, Any]:
    tree = ET.parse(str(xml_path))
    root = tree.getroot()
    if root.tag != "flow":
        raise ValueError("Root element must be <flow>")

    flow: dict[str, Any] = {
        "name": root.attrib.get("name", ""),
        "version": root.attrib.get("version", ""),
        "variables": {},
        "steps": [],
    }

    # variables
    vars_node = root.find("variables")
    if vars_node is not None:
        for var in vars_node.findall("var"):
            name = var.attrib.get("name")
            if not name:
                raise ValueError("<var> requires name attribute")
            value = var.attrib.get("value")
            flow["variables"][name] = value

    # steps
    steps_node = root.find("steps")
    if steps_node is None:
        raise ValueError("<steps> is required")

    flow["steps"] = [_parse_step_like(child) for child in list(steps_node)]
    return flow


def _parse_step_like(node: ET.Element) -> dict[str, Any]:
    if node.tag == "step":
        return _parse_step(node)
    if node.tag == "sequence":
        return {
            "type": "sequence",
            "children": [_parse_step_like(child) for child in list(node)],
        }
    if node.tag == "foreach":
        return _parse_foreach(node)
    if node.tag == "if":
        return _parse_if(node)
    if node.tag == "parallel":
        return _parse_parallel(node)
    if node.tag == "switch":
        return _parse_switch(node)
    raise ValueError(f"Unsupported control element: <{node.tag}>")


def _parse_step(node: ET.Element) -> dict[str, Any]:
    sid = node.attrib.get("id") or ""
    name = node.attrib.get("name") or ""
    action_el = node.find("action")
    if action_el is None or not (action_el.text and action_el.text.strip()):
        raise ValueError("<step> requires <action>")
    action = action_el.text.strip()

    params_el = node.find("params")
    params: dict[str, Any] = {}
    if params_el is not None:
        params = _element_to_dict(params_el)

    assigns = []
    for a in node.findall("assign"):
        var = a.attrib.get("var")
        frm = a.attrib.get("from")
        if not var or not frm:
            raise ValueError("<assign> requires var and from attributes")
        assigns.append({"var": var, "from": frm})

    step = {
        "type": "step",
        "id": sid,
        "name": name,
        "action": action,
        "params": params,
        "assign": assigns,
        "retry": int(node.attrib.get("retry", "0")),
        "timeout_ms": int(node.attrib.get("timeout_ms", "0")),
        "on_error": node.attrib.get("on_error", "fail"),
        "capture_error_to": node.attrib.get("capture_error_to", ""),
    }
    return step


def _parse_foreach(node: ET.Element) -> dict[str, Any]:
    items = node.attrib.get("items", "")
    as_var = node.attrib.get("as", "item")
    mode = node.attrib.get("mode", "serial")
    max_conc = int(node.attrib.get("max_concurrency", "0") or 0)
    children = [_parse_step_like(child) for child in list(node)]
    return {
        "type": "foreach",
        "items": items,
        "as": as_var,
        "mode": mode,
        "max_concurrency": max_conc,
        "children": children,
    }


def _parse_if(node: ET.Element) -> dict[str, Any]:
    test = node.attrib.get("test", "")
    then_el = node.find("then")
    else_el = node.find("else")
    then_children = []
    else_children = []
    if then_el is not None:
        then_children = [_parse_step_like(child) for child in list(then_el)]
    if else_el is not None:
        else_children = [_parse_step_like(child) for child in list(else_el)]
    return {
        "type": "if",
        "test": test,
        "then": then_children,
        "else": else_children,
    }


def _parse_parallel(node: ET.Element) -> dict[str, Any]:
    max_conc = int(node.attrib.get("max_concurrency", "0") or 0)
    children = [_parse_step_like(child) for child in list(node)]
    return {
        "type": "parallel",
        "max_concurrency": max_conc,
        "children": children,
    }


def _parse_switch(node: ET.Element) -> dict[str, Any]:
    expr = node.attrib.get("expr", "")
    cases: list[dict[str, Any]] = []
    default_children: list[dict[str, Any]] = []
    for child in list(node):
        if child.tag == "case":
            value = child.attrib.get("value", "")
            children = [_parse_step_like(c) for c in list(child)]
            cases.append({"value": value, "children": children})
        elif child.tag == "default":
            default_children = [_parse_step_like(c) for c in list(child)]
    return {"type": "switch", "expr": expr, "cases": cases, "default": default_children}


def _element_to_dict(el: ET.Element) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for child in list(el):
        # compute child value
        if len(list(child)) == 0:
            val: Any = (child.text or "")
        else:
            val = _element_to_dict(child)
        # aggregate repeated tags into lists
        if child.tag in result:
            existing = result[child.tag]
            if isinstance(existing, list):
                existing.append(val)
            else:
                result[child.tag] = [existing, val]
        else:
            result[child.tag] = val
    return result
