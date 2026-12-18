"""SQLAlchemy models."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def utcnow() -> datetime:
    """Naive UTC timestamp (SQLite stores no timezone)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Investigation(Base):
    """One uploaded image and (once analysed) its forensic result."""

    __tablename__ = "investigations"

    id: Mapped[str] = mapped_column(String(24), primary_key=True)
    original_filename: Mapped[str] = mapped_column(String(128))
    stored_filename: Mapped[str] = mapped_column(String(64))
    file_path: Mapped[str] = mapped_column(String(256))          # relative to the data folder
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    image_format: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    width: Mapped[int] = mapped_column(Integer, default=0)
    height: Mapped[int] = mapped_column(Integer, default=0)

    status: Mapped[str] = mapped_column(String(16), default="uploaded", index=True)
    stage: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    stage_index: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    analysis_type: Mapped[Optional[str]] = mapped_column(String(24), nullable=True, index=True)
    assessment: Mapped[Optional[str]] = mapped_column(String(24), nullable=True, index=True)
    category_key: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    suspicion_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    region_count: Mapped[int] = mapped_column(Integer, default=0)

    metadata_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    findings_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    visualization_paths: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    report_path: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)

    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    demo_id: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    demo_kind: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
