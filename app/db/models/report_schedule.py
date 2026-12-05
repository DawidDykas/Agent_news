"""Recurring e-mail report schedule model."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


class ReportSchedule(Base, UUIDMixin, TimestampMixin):
    """Recurring e-mail report schedule for one recipient."""

    __tablename__ = "report_schedules"

    recipient: Mapped[str] = mapped_column(String(320), nullable=False)
    period: Mapped[str] = mapped_column(String(10), nullable=False, default="24h")
    interval_minutes: Mapped[int] = mapped_column(nullable=False, default=1440)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    next_send_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
