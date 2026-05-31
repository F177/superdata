from __future__ import annotations
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional
import uuid

from .provenance import ProvenanceField


class Company(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    identifiers: dict[str, str] = {}  # keys: lei, cik, isin, vat, companies_house_id, ...
    name: Optional[ProvenanceField] = None
    description: Optional[ProvenanceField] = None
    founded: Optional[ProvenanceField] = None
    hq_country: Optional[ProvenanceField] = None
    hq_city: Optional[ProvenanceField] = None
    employees: Optional[ProvenanceField] = None
    industry: Optional[ProvenanceField] = None
    website: Optional[ProvenanceField] = None
    source_map: dict[str, str] = {}  # {source_type: url}
    data_quality_score: float = 0.0
    last_updated: datetime = Field(default_factory=datetime.utcnow)
