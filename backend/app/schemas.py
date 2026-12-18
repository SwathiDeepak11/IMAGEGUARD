"""Pydantic schemas (request bodies and response models)."""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

AnalysisType = Literal["full", "copy_move", "splicing", "object_removal"]


class ErrorResponse(BaseModel):
    detail: str
    code: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    database: Dict[str, Any]
    engine: Dict[str, Any]
    storage: Dict[str, Any]


class UploadResponse(BaseModel):
    investigation_id: str
    filename: str
    status: str
    metadata: Dict[str, Any]
    original_url: str


class AnalyzeRequest(BaseModel):
    analysis_type: AnalysisType = "full"
    threshold: Optional[float] = Field(default=None, ge=0.05, le=0.95)


class AnalyzeResponse(BaseModel):
    investigation_id: str
    status: str
    analysis_type: str
    status_url: str


class StageInfo(BaseModel):
    key: str
    label: str
    state: Literal["done", "active", "pending"]


class StatusResponse(BaseModel):
    investigation_id: str
    status: str
    stage: Optional[str] = None
    stage_label: Optional[str] = None
    stage_index: int = 0
    stages: List[StageInfo] = []
    progress: float = 0.0
    error: Optional[str] = None


class InvestigationSummary(BaseModel):
    id: str
    filename: str
    status: str
    analysis_type: Optional[str] = None
    analysis_label: Optional[str] = None
    assessment: Optional[str] = None
    assessment_label: Optional[str] = None
    category: Optional[str] = None
    category_key: Optional[str] = None
    suspicion_score: Optional[float] = None
    region_count: int = 0
    created_at: str
    duration_seconds: Optional[float] = None
    thumbnail_url: Optional[str] = None
    is_demo: bool = False
    width: int = 0
    height: int = 0


class InvestigationDetail(InvestigationSummary):
    error: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    findings: Optional[Dict[str, Any]] = None
    visualizations: Dict[str, str] = {}
    original_upload_url: Optional[str] = None
    report_url: Optional[str] = None
    demo_id: Optional[str] = None
    demo_kind: Optional[str] = None


class HistoryResponse(BaseModel):
    items: List[InvestigationSummary]
    total: int
    page: int
    page_size: int


class DashboardStats(BaseModel):
    total_analyzed: int
    authentic_looking: int
    potentially_manipulated: int
    inconclusive: int
    failed: int
    average_duration_seconds: Optional[float] = None
    type_distribution: List[Dict[str, Any]]
    monthly: List[Dict[str, Any]]
    recent: List[InvestigationSummary]


class DemoItem(BaseModel):
    id: str
    title: str
    category: str
    recommended_analysis: str
    summary: str
    how: str
    source: str = ""
    parameters: Dict[str, Any] = {}
    generated: bool = False
    original_url: Optional[str] = None
    manipulated_url: Optional[str] = None
    truth_mask_url: Optional[str] = None


class DemoListResponse(BaseModel):
    demos: List[DemoItem]
    notice: str


class DemoAnalyzeRequest(BaseModel):
    use: Literal["manipulated", "original"] = "manipulated"
    analysis_type: Optional[AnalysisType] = None


class ReportResponse(BaseModel):
    investigation_id: str
    report_url: str
    size_bytes: int
