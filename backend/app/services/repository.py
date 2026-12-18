"""Database access for investigations (all SQL lives here)."""
from __future__ import annotations

from datetime import timedelta
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import config
from ..models import Investigation, utcnow
from . import storage


def create_investigation(db: Session, *, inv_id: str, original_filename: str, stored_filename: str,
                         file_path: str, file_size: int, image_format: str, width: int, height: int,
                         metadata: Dict[str, Any], is_demo: bool = False, demo_id: Optional[str] = None,
                         demo_kind: Optional[str] = None) -> Investigation:
    inv = Investigation(
        id=inv_id, original_filename=original_filename, stored_filename=stored_filename, file_path=file_path,
        file_size=file_size, image_format=image_format, width=width, height=height, status="uploaded",
        stage="uploading", stage_index=1, metadata_json=metadata, is_demo=is_demo, demo_id=demo_id,
        demo_kind=demo_kind,
    )
    db.add(inv)
    db.commit()
    return inv


def get_investigation(db: Session, inv_id: str) -> Optional[Investigation]:
    if not storage.is_valid_id(inv_id):
        return None
    return db.get(Investigation, inv_id)


def list_investigations(db: Session, search: Optional[str] = None, analysis_type: Optional[str] = None,
                        assessment: Optional[str] = None, sort: str = "newest", page: int = 1,
                        page_size: int = config.DEFAULT_PAGE_SIZE) -> Tuple[List[Investigation], int]:
    conditions = [Investigation.status != "uploaded"]
    if search:
        conditions.append(func.lower(Investigation.original_filename).contains(search.strip().lower(), autoescape=True))
    if analysis_type:
        conditions.append(Investigation.analysis_type == analysis_type)
    if assessment:
        conditions.append(Investigation.assessment == assessment)
    total = db.execute(select(func.count()).select_from(Investigation).where(*conditions)).scalar_one()
    order = Investigation.created_at.asc() if sort == "oldest" else Investigation.created_at.desc()
    page_size = max(1, min(page_size, config.MAX_PAGE_SIZE))
    page = max(1, page)
    stmt = select(Investigation).where(*conditions).order_by(order).offset((page - 1) * page_size).limit(page_size)
    return list(db.execute(stmt).scalars().all()), int(total)


def delete_investigation(db: Session, inv: Investigation) -> None:
    inv_id, stored = inv.id, inv.stored_filename
    db.delete(inv)
    db.commit()
    storage.delete_files(inv_id, stored)


def clear_all(db: Session) -> int:
    rows = list(db.execute(select(Investigation)).scalars().all())
    for inv in rows:
        inv_id, stored = inv.id, inv.stored_filename
        db.delete(inv)
        db.commit()
        storage.delete_files(inv_id, stored)
    return len(rows)


def mark_stale_processing(db: Session) -> int:
    """Investigations left in 'processing' by a previous server run can never finish."""
    rows = list(db.execute(select(Investigation).where(Investigation.status == "processing")).scalars().all())
    for inv in rows:
        inv.status = "failed"
        inv.error_message = "The analysis was interrupted because the server restarted. Please run it again."
    if rows:
        db.commit()
    return len(rows)


def dashboard_stats(db: Session) -> Dict[str, Any]:
    """Every figure is computed from the database; nothing is invented."""
    def count(*conds) -> int:
        return int(db.execute(select(func.count()).select_from(Investigation).where(*conds)).scalar_one())

    done = Investigation.status == "completed"
    total = count(done)
    avg = db.execute(select(func.avg(Investigation.duration_seconds)).where(done)).scalar()

    dist: Dict[str, int] = {}
    for key, n in db.execute(select(Investigation.category_key, func.count()).where(done).group_by(Investigation.category_key)).all():
        dist[key or "none"] = int(n)
    labels = {"copy_move": "Copy-move", "splicing": "Splicing", "object_removal": "Object removal",
              "none": "No manipulation detected"}
    distribution = [{"key": k, "label": labels.get(k, k), "count": dist[k]} for k in
                    ("copy_move", "splicing", "object_removal", "none") if k in dist]

    # monthly counts for the last 12 months
    now = utcnow()
    months: List[str] = []
    y, m = now.year, now.month
    for _ in range(12):
        months.append(f"{y:04d}-{m:02d}")
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    months.reverse()
    buckets = {k: {"month": k, "total": 0, "suspicious": 0, "inconclusive": 0, "no_evidence": 0} for k in months}
    since = now - timedelta(days=400)
    for created, assessment in db.execute(select(Investigation.created_at, Investigation.assessment).where(done, Investigation.created_at >= since)).all():
        key = created.strftime("%Y-%m")
        if key in buckets:
            buckets[key]["total"] += 1
            if assessment in ("suspicious", "inconclusive", "no_evidence"):
                buckets[key][assessment] += 1

    recent = list(db.execute(select(Investigation).where(Investigation.status.in_(["completed", "failed", "processing"]))
                             .order_by(Investigation.created_at.desc()).limit(8)).scalars().all())
    return {
        "total_analyzed": total,
        "authentic_looking": count(done, Investigation.assessment == "no_evidence"),
        "potentially_manipulated": count(done, Investigation.assessment == "suspicious"),
        "inconclusive": count(done, Investigation.assessment == "inconclusive"),
        "failed": count(Investigation.status == "failed"),
        "average_duration_seconds": round(float(avg), 2) if avg is not None else None,
        "type_distribution": distribution,
        "monthly": [buckets[k] for k in months],
        "recent": recent,
    }
