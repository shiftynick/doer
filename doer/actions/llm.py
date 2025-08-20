from __future__ import annotations

import http.client
import json
import math
import os
import time
from typing import Any
from urllib.parse import urlparse

from ..engine.context import RunContext
from ..prompts import load_prompt

OPENROUTER_BASE = os.environ.get("OPENROUTER_BASE", "https://openrouter.ai/api/v1")
OPENROUTER_REFERER = os.environ.get("OPENROUTER_REFERER", "https://doer.local")
OPENROUTER_TITLE = os.environ.get("OPENROUTER_TITLE", "Doer")


def _post_json(url: str, headers: dict[str, str], payload: dict[str, Any]) -> dict[str, Any]:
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
    try:
        return json.loads(data.decode("utf-8"))
    except Exception:
        return {"raw": data.decode("utf-8", "ignore")}


def _estimate_tokens(text: str) -> int:
    # Rough heuristic: ~4 chars per token
    return int(math.ceil(len(text) / 4.0))


def action_llm_generate(params: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
    api_key = os.environ.get("OPENROUTER_API_KEY")
    model = params.get("model") or "openai/gpt-4o-mini"
    system = params.get("system") or load_prompt("defaults/llm_system.txt")
    prompt = params.get("prompt") or ""
    temperature = float(params.get("temperature", 0.2))
    max_tokens = int(params.get("max_tokens", 800))

    if ctx.dry_run:
        estimated_prompt_tokens = _estimate_tokens(str(system)) + _estimate_tokens(str(prompt))
        ctx.record(
            "llm.generate",
            model=model,
            prompt_preview=str(prompt)[:160],
            max_tokens=max_tokens,
            estimated_prompt_tokens=estimated_prompt_tokens,
        )
        return {"text": "[dry-run] llm.generate output"}

    if not api_key:
        raise OSError("OPENROUTER_API_KEY is required for llm.generate")

    url = OPENROUTER_BASE.rstrip("/") + "/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": OPENROUTER_REFERER,
        "X-Title": OPENROUTER_TITLE,
    }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    attempts = 0
    while True:
        attempts += 1
        try:
            data = _post_json(url, headers, payload)
            text = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            usage = data.get("usage")
            return {"text": text, "usage": usage}
        except Exception:
            if attempts >= 3:
                raise
            time.sleep(0.3 * attempts)


ACTION_REGISTRY = {
    "llm.generate": action_llm_generate,
}
