from __future__ import annotations

import cv2
import numpy as np
from fastapi import APIRouter

from .. import algorithms, config
from ..database import check_database
from ..schemas import HealthResponse
from ..services import residual_backend

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
def health() -> dict:
    db = check_database()
    ok = db["status"] == "ok"
    return {
        "status": "ok" if ok else "degraded",
        "app": config.APP_NAME,
        "version": config.APP_VERSION,
        "database": db,
        "engine": {"opencv": cv2.__version__, "numpy": np.__version__, "residual_backend": residual_backend.backend_name(),
                   "algorithm_version": config.ALGORITHM_VERSION},
        "storage": {"uploads": config.UPLOAD_DIR.exists(), "results": config.RESULTS_DIR.exists(),
                    "reports": config.REPORTS_DIR.exists()},
    }


@router.get("/info")
def info() -> dict:
    return {
        "app": config.APP_NAME,
        "tagline": config.APP_TAGLINE,
        "version": config.APP_VERSION,
        "supported_formats": ["JPG", "JPEG", "PNG", "WEBP"],
        "max_upload_bytes": config.MAX_UPLOAD_BYTES,
        "max_upload_mb": config.MAX_UPLOAD_BYTES // (1024 * 1024),
        "min_side_px": config.MIN_IMAGE_SIDE,
        "analysis_max_dimension": config.ANALYSIS_MAX_DIM,
        "analysis_types": [{"key": k, "label": config.ANALYSIS_LABELS[k]} for k in config.ANALYSIS_TYPES],
        "default_threshold": config.DEFAULT_HEAT_THRESHOLD,
        "score_bands": {"inconclusive_from": config.SCORE_INCONCLUSIVE, "suspicious_from": config.SCORE_SUSPICIOUS},
        "algorithms": algorithms.describe_algorithms(),
    }
