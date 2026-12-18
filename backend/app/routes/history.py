"""Investigation history, single investigation, delete, dashboard statistics."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import config
from ..database import get_db
from ..schemas import DashboardStats, HistoryResponse, InvestigationDetail
from ..services import repository, serializers

router = APIRouter(tags=["history"])

VALID_ASSESSMENTS = {"no_evidence", "suspicious", "inconclusive"}


@router.get("/investigations", response_model=HistoryResponse)
def list_history(
    search: Optional[str] = Query(default=None, max_length=100),
    analysis_type: Optional[str] = Query(default=None),
    assessment: Optional[str] = Query(default=None),
    sort: str = Query(default="newest"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=config.DEFAULT_PAGE_SIZE, ge=1, le=config.MAX_PAGE_SIZE),
    db: Session = Depends(get_db),
):
    if analysis_type and analysis_type not in config.ANALYSIS_TYPES:
        raise HTTPException(status_code=422, detail="Unknown analysis type.")
    if assessment and assessment not in VALID_ASSESSMENTS:
        raise HTTPException(status_code=422, detail="Unknown assessment value.")
    if sort not in ("newest", "oldest"):
        raise HTTPException(status_code=422, detail="sort must be 'newest' or 'oldest'.")
    rows, total = repository.list_investigations(db, search, analysis_type, assessment, sort, page, page_size)
    return {"items": [serializers.summary(r) for r in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/investigations/{investigation_id}", response_model=InvestigationDetail)
def get_investigation(investigation_id: str, db: Session = Depends(get_db)):
    inv = repository.get_investigation(db, investigation_id)
    if inv is None:
        raise HTTPException(status_code=404, detail="Investigation not found.")
    return serializers.detail(inv)


@router.delete("/investigations/{investigation_id}")
def delete_investigation(investigation_id: str, db: Session = Depends(get_db)):
    inv = repository.get_investigation(db, investigation_id)
    if inv is None:
        raise HTTPException(status_code=404, detail="Investigation not found.")
    repository.delete_investigation(db, inv)
    return {"deleted": investigation_id}


@router.delete("/investigations")
def clear_history(confirm: bool = Query(default=False), db: Session = Depends(get_db)):
    """Delete every investigation. Requires ?confirm=true so it can never happen by accident."""
    if not confirm:
        raise HTTPException(status_code=400, detail="Pass confirm=true to clear the whole history.")
    return {"deleted_count": repository.clear_all(db)}


@router.get("/stats/dashboard", response_model=DashboardStats)
def dashboard(db: Session = Depends(get_db)):
    stats = repository.dashboard_stats(db)
    stats["recent"] = [serializers.summary(r) for r in stats["recent"]]
    return stats
