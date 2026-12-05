"""Alerts raised by fetch and AI processing failures."""

import enum
from typing import Any

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin


class AlertType(enum.StrEnum):
    """Alert categories emitted by background tasks."""

    FETCH_FAILED = "fetch_failed"
    PARSE_ERROR = "parse_error"
    RATE_LIMIT = "rate_limit"
    CONFIGURATION_ERROR = "configuration_error"
    PROCESSING_ERROR = "processing_error"


class AlertSeverity(enum.StrEnum):
    """Alert severities used for filtering and display."""

    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class Alert(Base, UUIDMixin, TimestampMixin):
    """System alert tied to an optional source.

    ``alert_type`` and ``severity`` use string enums; indexes support unresolved
    and recent-alert queries.
    """

    __tablename__ = "alerts"

    source_id: Mapped[str | None] = mapped_column(
        ForeignKey("sources.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    alert_type: Mapped[AlertType] = mapped_column(
        Enum(AlertType, native_enum=False, length=50),
        nullable=False,
    )
    severity: Mapped[AlertSeverity] = mapped_column(
        Enum(AlertSeverity, native_enum=False, length=20),
        nullable=False,
        default=AlertSeverity.WARNING,
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_resolved: Mapped[bool] = mapped_column(default=False, nullable=False)
    resolved_at: Mapped[Any | None] = mapped_column(DateTime(timezone=True), nullable=True)

    source = relationship("Source", back_populates="alerts")

    __table_args__ = (
        Index("ix_alerts_source_resolved", "source_id", "is_resolved"),
        Index("ix_alerts_created_severity", "created_at", "severity"),
    )

    def __repr__(self) -> str:
        """Return a compact debug representation."""
        return (
            f"<Alert(id={self.id}, type={self.alert_type.value}, severity={self.severity.value})>"
        )
