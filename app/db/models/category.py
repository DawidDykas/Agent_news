"""Category taxonomy model."""

from sqlalchemy import JSON, DateTime, String, Text
from datetime import datetime
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin


class Category(Base, UUIDMixin, TimestampMixin):
    """Taxonomy entry used for classification, preferences and summaries."""

    __tablename__ = "categories"

    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    keywords: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    color: Mapped[str | None] = mapped_column(String(7), nullable=True)
    icon: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    processing_interval_minutes: Mapped[int] = mapped_column(default=60, nullable=False)
    processing_priority: Mapped[int] = mapped_column(default=5, nullable=False)
    last_processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    article_categories = relationship(
        "ArticleCategory", back_populates="category", lazy="dynamic", passive_deletes=True,
    )
    user_preferences = relationship(
        "UserPreference", back_populates="category", lazy="dynamic", passive_deletes=True,
    )

    def __repr__(self) -> str:
        """Return a compact debug representation."""
        return f"<Category(id={self.id}, name={self.name})>"
