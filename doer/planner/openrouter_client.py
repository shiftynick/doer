from __future__ import annotations

import http.client
import json
import os
from typing import Any
from urllib.parse import urlparse

BASE = os.environ.get("OPENROUTER_BASE", "https://openrouter.ai/api/v1")
REFERER = os.environ.get("OPENROUTER_REFERER", "https://doer.local")
TITLE = os.environ.get("OPENROUTER_TITLE", "Doer")


def _post(url: str, headers: dict[str, str], payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    parsed = urlparse(url)
    conn = http.client.HTTPSConnection(parsed.netloc, timeout=60)
    body = json.dumps(payload)
    path = parsed.path
    if parsed.query:
        path += "?" + parsed.query
    conn.request("POST", path, body=body, headers=headers)
    resp = conn.getresponse()
    data = resp.read()
    if resp.status >= 400:
        raise RuntimeError(f"HTTP {resp.status}: {data.decode('utf-8', 'ignore')}")
    meta = {
        "status": resp.status,
        "headers": {k: v for k, v in resp.getheaders()},
    }
    return json.loads(data.decode("utf-8")), meta


def create_completion(
    messages: list[dict[str, str]], model: str, temperature: float = 0.1, max_tokens: int = 5000
) -> str:
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise OSError("OPENROUTER_API_KEY is required")
    url = BASE.rstrip("/") + "/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": REFERER,
        "X-Title": TITLE,
    }
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    data, meta = _post(url, headers, payload)

    # Optional debug: write last request/response for troubleshooting
    if os.environ.get("DOER_DEBUG_PLANNER"):
        try:
            from pathlib import Path

            dbg = {
                "request": {
                    "url": url,
                    "model": model,
                    "messages_preview": [
                        {"role": m.get("role"), "content_preview": (m.get("content") or "")[:200]} for m in messages
                    ],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
                "response_meta": meta,
                "response": data,
            }
            p = Path(".doer/planner_debug.json")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(dbg, indent=2), encoding="utf-8")
        except Exception:
            pass

    # Validate shape and presence of content to avoid silently returning blank plans
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        # Include error info when available to aid debugging
        err = data.get("error") or {}
        message = err.get("message") if isinstance(err, dict) else None
        request_id = meta.get("headers", {}).get("x-request-id") or meta.get("headers", {}).get("X-Request-Id")
        parts = [f"OpenRouter returned no choices for model '{model}'"]
        if message:
            parts.append(f"Error: {message}")
        if request_id:
            parts.append(f"RequestId: {request_id}")
        raise RuntimeError(". ".join(parts))

    message_obj = choices[0].get("message") if isinstance(choices[0], dict) else None
    content = (message_obj or {}).get("content") if isinstance(message_obj, dict) else None
    if not isinstance(content, str) or not content.strip():
        request_id = meta.get("headers", {}).get("x-request-id") or meta.get("headers", {}).get("X-Request-Id")
        finish_reason = choices[0].get("finish_reason")
        msg = "OpenRouter returned empty completion content"
        if finish_reason:
            msg += f" (finish_reason={finish_reason})"
        if request_id:
            msg += f" RequestId: {request_id}"
        raise RuntimeError(msg)

    return content
