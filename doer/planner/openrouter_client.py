from __future__ import annotations

import http.client
import json
import os
from typing import Any
from urllib.parse import urlparse

BASE = os.environ.get("OPENROUTER_BASE", "https://openrouter.ai/api/v1")
REFERER = os.environ.get("OPENROUTER_REFERER", "https://doer.local")
TITLE = os.environ.get("OPENROUTER_TITLE", "Doer")


def _post(url: str, headers: dict[str, str], payload: dict[str, Any]) -> dict[str, Any]:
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
    return json.loads(data.decode("utf-8"))


def create_completion(messages: list[dict[str, str]], model: str, temperature: float = 0.1, max_tokens: int = 1200) -> str:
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
    data = _post(url, headers, payload)
    return data.get("choices", [{}])[0].get("message", {}).get("content", "")
