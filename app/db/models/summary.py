from sqlalchemy import JSON, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin


class Summary(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "summaries"

    article_id: Mapped[str] = mapped_column(
        ForeignKey("articles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    model_provider: Mapped[str] = mapped_column(String(50), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    summary_text: Mapped[str] = mapped_column(Text, nullable=False)
    key_points: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    sentiment: Mapped[str | None] = mapped_column(String(20), nullable=True)
    tokens_used: Mapped[int | None] = mapped_column(nullable=True)
    processing_time_ms: Mapped[int | None] = mapped_column(nullable=True)

    article = relationship("Article", back_populates="summaries")

    __table_args__ = (Index("ix_summaries_article_provider", "article_id", "model_provider"),)

    def __repr__(self) -> str:
        return f"<Summary(id={self.id}, article={self.article_id}, provider={self.model_provider})>"


class UserPreference(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "user_preferences"

    user_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    category_id: Mapped[str] = mapped_column(
        ForeignKey("categories.id", ondelete="CASCADE"),
        nullable=False,
    )
    weight: Mapped[float] = mapped_column(default=1.0, nullable=False)

    category = relationship("Category", back_populates="user_preferences")

    __table_args__ = (
        UniqueConstraint("user_id", "category_id", name="uq_user_preference"),
        Index("ix_user_preferences_user_weight", "user_id", "weight"),
    )

    def __repr__(self) -> str:
        return f"<UserPreference(user={self.user_id}, category={self.category_id}, weight={self.weight})>"
