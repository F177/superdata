from pydantic import BaseModel
from datetime import datetime
from typing import Any


class ProvenanceField(BaseModel):
    value: Any
    source: str
    scraped_at: datetime
    confidence: float  # 0.0–1.0
    history: list[dict] = []
