"""HTML → clean text → structured extraction via Qwen.

bs4 + lxml strip navigation/boilerplate; the remaining text is short enough
for a single LLM call (≤8k tokens).
"""
from __future__ import annotations

from pydantic import BaseModel

from .llm_client import LLMUnavailable, extract_structured


def html_to_text(html: str, max_chars: int = 12_000) -> str:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "lxml")
    for tag in soup.find_all(["script", "style", "nav", "footer", "header", "aside"]):
        tag.decompose()
    text = soup.get_text(separator="\n", strip=True)
    # Collapse excessive blank lines
    lines = [l for l in text.splitlines() if l.strip()]
    return "\n".join(lines)[:max_chars]


def extract_from_html(html: str, schema: type[BaseModel]) -> BaseModel | None:
    """
    Clean the HTML and run LLM extraction.
    Returns None if LLM is unavailable; raises on schema validation failure.
    """
    text = html_to_text(html)
    try:
        return extract_structured(text, schema)
    except LLMUnavailable:
        return None  # caller should check for None and skip or fallback
