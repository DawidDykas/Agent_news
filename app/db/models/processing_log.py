"""Audit model for background task execution."""

from sqlalchemy import JSON, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin


class ProcessingLog(Base, UUIDMixin, TimestampMixin):
    """Audit record for background task execution.

    Defined for future use; no task currently writes to this table.
    """

    __tablename__ = "processing_logs"

    task_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    source_id: Mapped[str | None] = mapped_column(
        ForeignKey("sources.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    article_id: Mapped[str | None] = mapped_column(
        ForeignKey("articles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(nullable=True)
    log_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    source = relationship("Source", lazy="raise")
    article = relationship("Article", lazy="raise")

    __table_args__ = (
        Index("ix_processing_logs_task_created", "task_name", "created_at"),
        Index("ix_processing_logs_source_status", "source_id", "status"),
    )

    def __repr__(self) -> str:
        """Return a compact debug representation."""
        return f"<ProcessingLog(id={self.id}, task={self.task_name}, status={self.status})>"
