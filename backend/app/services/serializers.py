"""Turn ORM rows into the JSON shapes the API returns."""
from __future__ import annotations

from typing import Any, Dict

from .. import config
from ..models import Investigation
from .pipeline import ASSESSMENT_LABELS, STAGES


def _iso(dt) -> str:
    return dt.isoformat() + "Z" if dt else ""


def file_url(inv_id: str, name: str) -> str:
    return f"/api/investigations/{inv_id}/files/{name}"


def summary(inv: Investigation) -> Dict[str, Any]:
    viz = inv.visualization_paths or {}
    return {
        "id": inv.id,
        "filename": inv.original_filename,
        "status": inv.status,
        "analysis_type": inv.analysis_type,
        "analysis_label": config.ANALYSIS_LABELS.get(inv.analysis_type or "", None),
        "assessment": inv.assessment,
        "assessment_label": ASSESSMENT_LABELS.get(inv.assessment or "", None),
        "category": inv.category,
        "category_key": inv.category_key,
        "suspicion_score": inv.suspicion_score,
        "region_count": inv.region_count or 0,
        "created_at": _iso(inv.created_at),
        "duration_seconds": inv.duration_seconds,
        "thumbnail_url": file_url(inv.id, viz["thumb"]) if "thumb" in viz else None,
        "is_demo": bool(inv.is_demo),
        "width": inv.width or 0,
        "height": inv.height or 0,
    }


def detail(inv: Investigation) -> Dict[str, Any]:
    out = summary(inv)
    viz = inv.visualization_paths or {}
    out.update({
        "error": inv.error_message,
        "metadata": inv.metadata_json,
        "findings": inv.findings_json,
        "visualizations": {k: file_url(inv.id, v) for k, v in viz.items()},
        "original_upload_url": f"/api/investigations/{inv.id}/original",
        "report_url": f"/api/investigations/{inv.id}/report" if inv.status == "completed" else None,
        "demo_id": inv.demo_id,
        "demo_kind": inv.demo_kind,
    })
    return out


def status_payload(inv: Investigation) -> Dict[str, Any]:
    keys = [k for k, _ in STAGES]
    if inv.status == "completed":
        current = len(keys)
    else:
        current = max(0, min(len(keys) - 1, inv.stage_index or 0))
    stages = []
    for i, (key, label) in enumerate(STAGES):
        if inv.status == "completed" or i < current:
            state = "done"
        elif i == current and inv.status in ("processing", "failed"):
            state = "active"
        else:
            state = "pending"
        stages.append({"key": key, "label": label, "state": state})
    label = dict(STAGES).get(inv.stage or "", None)
    return {
        "investigation_id": inv.id,
        "status": inv.status,
        "stage": inv.stage,
        "stage_label": label,
        "stage_index": current,
        "stages": stages,
        "progress": round(current / len(keys), 3),
        "error": inv.error_message if inv.status == "failed" else None,
    }
