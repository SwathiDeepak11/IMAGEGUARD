"""Upload, start analysis, poll status, fetch the result."""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from .. import config
from ..database import get_db
from ..schemas import AnalyzeRequest, AnalyzeResponse, InvestigationDetail, StatusResponse, UploadResponse
from ..services import metadata as metadata_service
from ..services import repository, runner, serializers, storage
from ..services.validation import validate_image_bytes

router = APIRouter(tags=["analysis"])


def _get_or_404(db: Session, investigation_id: str):
    inv = repository.get_investigation(db, investigation_id)
    if inv is None:
        raise HTTPException(status_code=404, detail="Investigation not found.")
    return inv


def create_from_bytes(db: Session, data: bytes, filename: str, *, is_demo: bool = False,
                      demo_id=None, demo_kind=None):
    """Validate, store and register an image. Shared by /upload and the demo endpoint."""
    validated = validate_image_bytes(data, filename)          # raises ImageValidationError
    inv_id, stored = storage.save_upload(data, validated.extension)
    try:
        meta = metadata_service.extract_metadata(data, validated.display_name, validated.size_bytes)
        return repository.create_investigation(
            db, inv_id=inv_id, original_filename=validated.display_name, stored_filename=stored,
            file_path=f"uploads/{stored}", file_size=validated.size_bytes, image_format=validated.format,
            width=validated.width, height=validated.height, metadata=runner.jsonable(meta),
            is_demo=is_demo, demo_id=demo_id, demo_kind=demo_kind,
        )
    except Exception:
        storage.delete_files(inv_id, stored)
        raise


@router.post("/upload", response_model=UploadResponse, status_code=201)
async def upload_image(file: UploadFile = File(...), db: Session = Depends(get_db)):
    # read at most limit+1 bytes so an oversized upload is rejected without filling memory
    data = await file.read(config.MAX_UPLOAD_BYTES + 1)
    inv = create_from_bytes(db, data, file.filename or "image")
    return {
        "investigation_id": inv.id,
        "filename": inv.original_filename,
        "status": inv.status,
        "metadata": inv.metadata_json or {},
        "original_url": f"/api/investigations/{inv.id}/original",
    }


def start_analysis(db: Session, inv, analysis_type: str, threshold, background: BackgroundTasks) -> None:
    if inv.status == "processing":
        raise HTTPException(status_code=409, detail="This image is already being analysed.")
    inv.status = "processing"
    inv.stage = "preprocessing"
    inv.stage_index = 1
    inv.analysis_type = analysis_type
    inv.error_message = None
    db.commit()
    background.add_task(runner.run_investigation, inv.id, analysis_type, threshold)


@router.post("/analyze/{investigation_id}", response_model=AnalyzeResponse, status_code=202)
def analyze_image(investigation_id: str, body: AnalyzeRequest, background: BackgroundTasks,
                  db: Session = Depends(get_db)):
    inv = _get_or_404(db, investigation_id)
    start_analysis(db, inv, body.analysis_type, body.threshold, background)
    return {
        "investigation_id": inv.id,
        "status": "processing",
        "analysis_type": body.analysis_type,
        "status_url": f"/api/investigations/{inv.id}/status",
    }


@router.get("/investigations/{investigation_id}/status", response_model=StatusResponse)
def analysis_status(investigation_id: str, db: Session = Depends(get_db)):
    return serializers.status_payload(_get_or_404(db, investigation_id))


@router.get("/results/{investigation_id}", response_model=InvestigationDetail)
def analysis_result(investigation_id: str, db: Session = Depends(get_db)):
    """Retrieve the analysis result (same payload as GET /investigations/{id})."""
    return serializers.detail(_get_or_404(db, investigation_id))
