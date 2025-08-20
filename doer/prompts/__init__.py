from __future__ import annotations

import os
from pathlib import Path
from typing import Any

_CACHE: dict[str, str] = {}


def load_prompt(path: str, **kwargs: Any) -> str:
    """
    Load a prompt from a text file and optionally substitute placeholders.
    
    Args:
        path: Relative path from prompts directory (e.g., "planner/system.txt")
        **kwargs: Keyword arguments for template substitution
        
    Returns:
        The loaded and formatted prompt text
    """
    if path not in _CACHE:
        # Allow override via environment variable
        prompts_dir = os.environ.get("DOER_PROMPTS_DIR")
        if prompts_dir:
            base_path = Path(prompts_dir)
        else:
            base_path = Path(__file__).parent
        
        full_path = base_path / path
        if not full_path.exists():
            raise FileNotFoundError(f"Prompt file not found: {full_path}")
        
        _CACHE[path] = full_path.read_text(encoding="utf-8").strip()
    
    prompt = _CACHE[path]
    
    # Substitute placeholders if kwargs provided
    if kwargs:
        for key, value in kwargs.items():
            placeholder = f"{{{key}}}"
            if placeholder in prompt:
                prompt = prompt.replace(placeholder, str(value))
    
    return prompt