"""Background execution of one investigation (analysis -> PDF -> database)."""
from __future__ import annotations

import copy
import logging
import time
from pathlib import Path
from typing import Any, Dict, Optional

from .. import config
from ..database import SessionLocal
from ..models import Investigation, utcnow
from .jsonutil import jsonable  # noqa: F401  (re-exported for the routes)
from . import demo_generator, metadata as metadata_service, pipeline, report_generator, storage

log = logging.getLogger("imageguard.runner")
STAGE_INDEX = {key: i for i, (key, _) in enumerate(pipeline.STAGES)}
CATEGORY_KEYS = {v: k for k, v in pipeline.CATEGORY_LABELS.items()}


def build_report_for(inv: Investigation) -> Path:
    """(Re)generate the PDF report for a completed investigation."""
    record = {
        "id": inv.id,
        "original_filename": inv.original_filename,
        "created_at": inv.created_at.isoformat() + "Z" if inv.created_at else None,
        "is_demo": inv.is_demo,
    }
    return report_generator.generate_report(
        record, inv.findings_json or {}, inv.metadata_json or {}, storage.results_dir(inv.id), storage.report_file(inv.id)
    )


def _set_stage(db, inv: Investigation, stage: str) -> None:
    inv.stage = stage
    inv.stage_index = STAGE_INDEX.get(stage, inv.stage_index)
    db.commit()


def run_investigation(investigation_id: str, analysis_type: str, threshold: Optional[float] = None) -> None:
    """Executed by FastAPI's BackgroundTasks (own DB session, never raises)."""
    db = SessionLocal()
    try:
        inv = db.get(Investigation, investigation_id)
        if inv is None:
            return
        started = time.perf_counter()
        image_path = storage.upload_path(inv.stored_filename)
        if image_path is None or not image_path.exists():
            raise FileNotFoundError("stored upload is missing")
        out_dir = storage.reset_results(inv.id)
        truth = None
        if inv.is_demo and inv.demo_kind == "manipulated" and inv.demo_id:
            truth = demo_generator.demo_file(inv.demo_id, "truth_mask")

        findings = pipeline.run_analysis(
            image_path, out_dir, analysis_type,
            progress=lambda stage: _set_stage(db, inv, stage),
            threshold=threshold or config.DEFAULT_HEAT_THRESHOLD,
            truth_mask_path=truth,
        )
        findings = jsonable(findings)

        _set_stage(db, inv, "report")
        inv.analysis_type = analysis_type
        inv.findings_json = findings
        inv.visualization_paths = findings["visualizations"]
        inv.assessment = findings["assessment"]
        inv.category = findings["category"]
        inv.category_key = CATEGORY_KEYS.get(findings["category"], "none")
        inv.suspicion_score = findings["suspicion_score"]
        inv.region_count = findings["region_count"]
        # metadata already stored at upload time; refresh it so every field is present
        meta = metadata_service.extract_metadata(image_path, inv.original_filename, inv.file_size)
        inv.metadata_json = jsonable(meta)
        db.commit()

        try:
            report_path = build_report_for(inv)
            inv.report_path = f"reports/{report_path.name}"
        except Exception:
            log.exception("PDF generation failed for %s", inv.id)
            findings.setdefault("warnings", []).append(
                "The PDF report could not be generated automatically; it will be retried when you download it.")
            inv.findings_json = copy.deepcopy(findings)   # new object so the JSON column change is detected
            inv.report_path = None

        inv.duration_seconds = round(time.perf_counter() - started, 3)
        inv.completed_at = utcnow()
        inv.status = "completed"
        inv.stage = "report"
        inv.error_message = None
        db.commit()
    except Exception as exc:  # never leave a record stuck in 'processing'
        log.exception("Analysis failed for %s", investigation_id)
        db.rollback()
        try:
            inv = db.get(Investigation, investigation_id)
            if inv is not None:
                inv.status = "failed"
                inv.error_message = (f"The analysis could not be completed ({type(exc).__name__}). "
                                     "The image may be unusual or corrupt; try another image.")
                db.commit()
        except Exception:  # pragma: no cover
            log.exception("Could not record failure for %s", investigation_id)
    finally:
        db.close()
