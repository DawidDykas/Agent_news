"""Generated category and aggregate summary model."""

from sqlalchemy import JSON, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin


class CategorySummary(Base, UUIDMixin, TimestampMixin):
    """Generated summary for one category and period.

    A ``NULL`` category stores the aggregate report; PostgreSQL unique constraints
    do not cover that row.
    """

    __tablename__ = "category_summaries"

    category_id: Mapped[str | None] = mapped_column(
        ForeignKey("categories.id", ondelete="CASCADE"), nullable=True, index=True
    )
    period: Mapped[str] = mapped_column(Text, nullable=False)
    summary_text: Mapped[str] = mapped_column(Text, nullable=False)
    key_points: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    article_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    language: Mapped[str | None] = mapped_column(String(10), nullable=True)
    category = relationship("Category")

    __table_args__ = (UniqueConstraint("category_id", "period", name="uq_category_summary_period"),)
