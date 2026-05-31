"""Pydantic schemas for LLM-structured extraction outputs."""
from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


class SECFilingExtract(BaseModel):
    """Extracted from EDGAR 10-K / 10-Q full text via LLM."""
    revenue: Optional[float] = None
    net_income: Optional[float] = None
    eps: Optional[float] = None
    period_end: Optional[date] = None
    executives: list[dict] = Field(default_factory=list)
    subsidiaries: list[str] = Field(default_factory=list)
    risk_factors: list[str] = Field(default_factory=list)


class CompanyPageExtract(BaseModel):
    """Extracted from company About / Overview page via LLM."""
    description: str = ""
    founded_year: Optional[int] = None
    hq_city: Optional[str] = None
    hq_country: Optional[str] = None
    products: list[str] = Field(default_factory=list)
    employee_count: Optional[int] = None


class NewsEventExtract(BaseModel):
    """Extracted from press releases and news articles via LLM."""
    event_type: str = "unknown"
    acquirer: Optional[str] = None
    target: Optional[str] = None
    deal_value_usd: Optional[float] = None
    date: Optional[date] = None
    companies_mentioned: list[str] = Field(default_factory=list)
    summary: str = ""


class PatentExtract(BaseModel):
    """One patent record from structured patent APIs."""
    title: str
    patent_number: str
    filing_date: Optional[date] = None
    grant_date: Optional[date] = None
    inventors: list[str] = Field(default_factory=list)
    assignee: Optional[str] = None
    abstract: str = ""


class JobPostingExtract(BaseModel):
    """One job posting from career pages or ATS APIs."""
    title: str
    location: Optional[str] = None
    department: Optional[str] = None
    url: Optional[str] = None
    posted_date: Optional[date] = None
    employment_type: Optional[str] = None
