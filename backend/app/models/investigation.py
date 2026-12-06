"""SQLAlchemy ORM model for persisted URL X-RAY investigations."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import DateTime, Float, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.database import Base


class Investigation(Base):
    """Persisted diagnostic investigation record (sanitized metadata only)."""

    __tablename__ = "investigations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    original_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    normalized_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    hostname: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    overall_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    http_status_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_duration_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    dns_result: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    tcp_result: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    tls_result: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    http_result: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    security_result: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    timing_result: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    stage_errors: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
