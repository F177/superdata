"""Pydantic response schemas for the SuperData API."""
from typing import Optional
from pydantic import BaseModel


class FinancialPoint(BaseModel):
    metric: str
    value: float
    source: str
    period: Optional[str] = None
    confidence: float


class RelationshipItem(BaseModel):
    rel: str
    to: Optional[str] = None
    name: Optional[str] = None


class CompanyResponse(BaseModel):
    company_id: str
    name: Optional[str] = None
    cik: Optional[str] = None
    quality_score: Optional[float] = None
    financials: list[FinancialPoint] = []
    relationships: list[RelationshipItem] = []


class SimilarCompany(BaseModel):
    company_id: str
    name: str
    score: float


class QualityResponse(BaseModel):
    company_id: str
    quality_score: float
    needs_recrawl: bool
    issues_count: int
    assessed_at: str


class SearchQuery(BaseModel):
    query: str
    top_k: int = 10


class SearchResult(BaseModel):
    company_id: Optional[str] = None
    name: Optional[str] = None
    score: float
