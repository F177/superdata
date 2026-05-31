from fastapi import APIRouter, HTTPException, Query
from api.schemas import CompanyResponse, FinancialPoint, RelationshipItem, SimilarCompany, QualityResponse

router = APIRouter(prefix="/company", tags=["company"])


@router.get("/{company_id}", response_model=CompanyResponse)
def get_company(company_id: str):
    from quality.retrieve import retrieve
    from core.db.mongo import get_db

    snap = retrieve(company_id)
    doc = snap.get("company_doc") or {}

    db = get_db()
    quality_doc = db["quality_assessments"].find_one(
        {"company_id": company_id}, {"_id": 0}
    )

    return CompanyResponse(
        company_id=company_id,
        name=doc.get("name"),
        cik=doc.get("cik"),
        quality_score=quality_doc.get("quality_score") if quality_doc else None,
        financials=[
            FinancialPoint(**{k: v for k, v in f.items() if k in FinancialPoint.model_fields})
            for f in snap.get("financials", [])
        ],
        relationships=[
            RelationshipItem(**r) for r in snap.get("relationships", [])
        ],
    )


@router.get("/{company_id}/financials", response_model=list[FinancialPoint])
def get_financials(company_id: str):
    from quality.retrieve import retrieve

    snap = retrieve(company_id)
    return [
        FinancialPoint(**{k: v for k, v in f.items() if k in FinancialPoint.model_fields})
        for f in snap.get("financials", [])
    ]


@router.get("/{company_id}/similar", response_model=list[SimilarCompany])
def get_similar(company_id: str, top_k: int = Query(default=5, ge=1, le=20)):
    from graph.similarity import find_similar

    results = find_similar(company_id, top_k=top_k)
    return [SimilarCompany(**r) for r in results]


@router.get("/{company_id}/quality", response_model=QualityResponse)
def get_quality(company_id: str):
    from core.db.mongo import get_db

    db = get_db()
    doc = db["quality_assessments"].find_one({"company_id": company_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="No quality assessment found")
    return QualityResponse(**{k: v for k, v in doc.items() if k in QualityResponse.model_fields})
