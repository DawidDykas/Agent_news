"""News source model and its protocol and status enums."""

import enum
from typing import Any

from sqlalchemy import JSON, DateTime, Enum, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin


class SourceType(enum.StrEnum):
    """Supported source protocols."""

    RSS = "rss"
    HTML = "html"
    API = "api"


class SourceStatus(enum.StrEnum):
    """Lifecycle status of a source."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    ERROR = "error"


class Source(Base, UUIDMixin, TimestampMixin):
    """RSS, HTML or API source with fetch health tracking.

    ``url`` is not unique at the database level.
    """

    __tablename__ = "sources"

    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    source_type: Mapped[SourceType] = mapped_column(
        Enum(SourceType, native_enum=False, length=20),
        nullable=False,
        default=SourceType.RSS,
    )
    category: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    status: Mapped[SourceStatus] = mapped_column(
        Enum(SourceStatus, native_enum=False, length=20),
        nullable=False,
        default=SourceStatus.ACTIVE,
    )
    fetch_interval_minutes: Mapped[int] = mapped_column(default=60, nullable=False)
    last_fetched_at: Mapped[Any | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_success_at: Mapped[Any | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    consecutive_failures: Mapped[int] = mapped_column(default=0, nullable=False)
    max_failures_before_alert: Mapped[int] = mapped_column(default=3, nullable=False)
    headers: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    selectors: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    articles = relationship(
        "Article", back_populates="source", lazy="dynamic", passive_deletes=True,
    )
    alerts = relationship("Alert", back_populates="source", lazy="dynamic", passive_deletes=True)

    __table_args__ = (
        Index("ix_sources_status_type", "status", "source_type"),
        Index("ix_sources_last_fetched", "last_fetched_at"),
    )

    def __repr__(self) -> str:
        """Return a compact debug representation."""
        return f"<Source(id={self.id}, name={self.name}, type={self.source_type.value})>"
