"""Qwen 2.5 via Ollama — structured JSON extraction from text.

Set OLLAMA_URL env var to override the default endpoint.
Set OLLAMA_MODEL to switch models (default: qwen2.5:72b).
"""
import json
import os

import httpx
from pydantic import BaseModel

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434")
MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:72b")


class LLMUnavailable(Exception):
    pass


def is_available() -> bool:
    """Ping Ollama; returns False rather than raising."""
    try:
        r = httpx.get(f"{OLLAMA_URL}/api/tags", timeout=3)
        return r.status_code == 200
    except Exception:
        return False


def extract_structured(
    text: str,
    schema: type[BaseModel],
    max_chars: int = 8_000,
    timeout: int = 120,
) -> BaseModel:
    """
    Extract structured data from text using Qwen.
    Raises LLMUnavailable if Ollama is not reachable.
    Raises ValidationError if the model output doesn't match the schema.
    """
    prompt = (
        "Extract information from the following text and return ONLY valid JSON "
        "matching this schema. No markdown, no explanation — just the JSON object.\n\n"
        f"Schema:\n{json.dumps(schema.model_json_schema(), indent=2)}\n\n"
        f"Text:\n{text[:max_chars]}\n\nJSON:"
    )

    try:
        resp = httpx.post(
            f"{OLLAMA_URL}/api/generate",
            json={"model": MODEL, "prompt": prompt, "stream": False},
            timeout=timeout,
        )
        resp.raise_for_status()
    except Exception as e:
        raise LLMUnavailable(f"Ollama unreachable at {OLLAMA_URL}: {e}") from e

    raw = resp.json()["response"].strip()

    # Strip markdown code fences if the model added them
    if raw.startswith("```"):
        parts = raw.split("```")
        raw = parts[1].lstrip("json").strip() if len(parts) > 1 else raw

    return schema.model_validate_json(raw)
