from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from ..actions.specs import ACTIONS
from ..engine.parser import parse_flow
from ..engine.validator import validate_flow
from ..prompts import load_prompt
from .openrouter_client import create_completion
from .prompt import PLANNER_INSTRUCTIONS, SYSTEM_PROMPT


def _format_action_specs() -> str:
    lines: list[str] = []
    for a in ACTIONS:
        lines.append(f"- {a['name']}: {a['description']}")
        lines.append("  params:")
        for k, v in a["params"].items():
            req = "required" if v.get("required") else "optional"
            lines.append(f"    - {k}: {v['type']} ({req})")
        lines.append(f"  returns: {a['returns']}")
    return "\n".join(lines)


def plan_flow(
    task: str,
    model: str = "anthropic/claude-3.5-sonnet:beta",
    name: str = "planned_flow",
    attempts: int = 2,
    completion_fn: Callable[[list[dict[str, str]], str, float, int], str] | None = None,
    temperature: float = 0.1,
    max_tokens: int = 1200,
) -> str:
    action_specs = _format_action_specs()
    user_prompt = load_prompt("planner/instructions.txt", task=task, action_specs=action_specs)

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]

    complete = completion_fn or create_completion

    for i in range(attempts):
        xml = complete(messages, model=model, temperature=temperature, max_tokens=max_tokens)
        xml = _extract_xml(xml)
        try:
            tmp = Path(".doer/planner_out.xml")
            tmp.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(xml, encoding="utf-8")
            flow = parse_flow(tmp)
            issues = validate_flow(flow, tmp)
            if not issues:
                if not flow.get("name"):
                    xml = xml.replace("<flow ", f"<flow name=\"{name}\" ", 1)
                head = xml.partition("<flow ")[2].split(">", 1)[0]
                if "version=" not in head:
                    xml = xml.replace("<flow ", "<flow version=\"1.0\" ", 1)
                return xml
            messages.append({"role": "assistant", "content": xml})
            validation_error_prompt = load_prompt("planner/validation_error.txt", issues=issues)
            messages.append({"role": "user", "content": validation_error_prompt})
        except Exception as exc:
            messages.append({"role": "assistant", "content": xml})
            parsing_error_prompt = load_prompt("planner/parsing_error.txt", exc=exc)
            messages.append({"role": "user", "content": parsing_error_prompt})
    return xml


def _extract_xml(s: str) -> str:
    start = s.find("<flow")
    if start == -1:
        return s
    end = s.rfind("</flow>")
    if end == -1:
        return s[start:]
    return s[start:end+7]
