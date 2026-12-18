"""Serve generated visualisations, the stored upload and the PDF report (whitelisted names only)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas import ReportResponse
from ..services import repository, runner, storage

router = APIRouter(tags=["files"])

_MEDIA = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
_HEADERS = {"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=300"}


def _inv_or_404(db: Session, investigation_id: str):
    inv = repository.get_investigation(db, investigation_id)
    if inv is None:
        raise HTTPException(status_code=404, detail="Investigation not found.")
    return inv


@router.get("/investigations/{investigation_id}/files/{name}")
def get_visualization(investigation_id: str, name: str, download: bool = Query(default=False),
                      db: Session = Depends(get_db)):
    inv = _inv_or_404(db, investigation_id)
    allowed = set((inv.visualization_paths or {}).values())
    if not storage.FILE_NAME_RE.match(name) or name not in allowed:
        raise HTTPException(status_code=404, detail="File not found.")
    path = storage.results_dir(inv.id) / name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="File not found.")
    media = _MEDIA[path.suffix.lower()]
    if download:
        return FileResponse(path, media_type=media, filename=f"{inv.id}_{name}", headers=_HEADERS)
    return FileResponse(path, media_type=media, headers=_HEADERS)


@router.get("/investigations/{investigation_id}/original")
def get_original(investigation_id: str, download: bool = Query(default=False), db: Session = Depends(get_db)):
    inv = _inv_or_404(db, investigation_id)
    path = storage.upload_path(inv.stored_filename)
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="File not found.")
    media = _MEDIA.get(path.suffix.lower(), "application/octet-stream")
    if download:
        return FileResponse(path, media_type=media, filename=inv.original_filename, headers=_HEADERS)
    return FileResponse(path, media_type=media, headers=_HEADERS)


def _ensure_report(db: Session, inv):
    if inv.status != "completed":
        raise HTTPException(status_code=409, detail="The analysis has not finished yet.")
    path = storage.report_file(inv.id)
    if not path.is_file():
        try:
            runner.build_report_for(inv)
        except Exception:
            raise HTTPException(status_code=500, detail="The PDF report could not be generated.")
        inv.report_path = f"reports/{path.name}"
        db.commit()
    return path


@router.get("/investigations/{investigation_id}/report")
def download_report(investigation_id: str, db: Session = Depends(get_db)):
    inv = _inv_or_404(db, investigation_id)
    path = _ensure_report(db, inv)
    return FileResponse(path, media_type="application/pdf", filename=f"IMAGEGUARD_{inv.id}_report.pdf", headers=_HEADERS)


@router.post("/investigations/{investigation_id}/report", response_model=ReportResponse)
def regenerate_report(investigation_id: str, db: Session = Depends(get_db)):
    inv = _inv_or_404(db, investigation_id)
    if inv.status != "completed":
        raise HTTPException(status_code=409, detail="The analysis has not finished yet.")
    try:
        path = runner.build_report_for(inv)
    except Exception:
        raise HTTPException(status_code=500, detail="The PDF report could not be generated.")
    inv.report_path = f"reports/{path.name}"
    db.commit()
    return {"investigation_id": inv.id, "report_url": f"/api/investigations/{inv.id}/report",
            "size_bytes": path.stat().st_size}
