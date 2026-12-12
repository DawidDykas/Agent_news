"""Article and article-to-category association models."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin


class Article(Base, UUIDMixin, TimestampMixin):
    """Fetched article with optional body, summary and raw HTML.

    ``url`` is globally unique and deleting a source cascades to its articles.
    """

    __tablename__ = "articles"

    source_id: Mapped[str] = mapped_column(
        ForeignKey("sources.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    url: Mapped[str] = mapped_column(Text, unique=True, nullable=False, index=True)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    author: Mapped[str | None] = mapped_column(String(255), nullable=True)
    published_at: Mapped[Any | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )
    fetched_at: Mapped[Any] = mapped_column(DateTime(timezone=True), nullable=False, default=None)
    language: Mapped[str] = mapped_column(String(10), default="pl", nullable=False)
    word_count: Mapped[int | None] = mapped_column(nullable=True)
    raw_html: Mapped[str | None] = mapped_column(Text, nullable=True)
    article_meta: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ai_classified_at: Mapped[Any | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )

    source = relationship("Source", back_populates="articles")
    categories = relationship(
        "ArticleCategory", back_populates="article", lazy="dynamic", passive_deletes=True,
    )
    summaries = relationship(
        "Summary", back_populates="article", lazy="dynamic", passive_deletes=True,
    )

    __table_args__ = (
        Index("ix_articles_source_published", "source_id", "published_at"),
        Index("ix_articles_fetched_at", "fetched_at"),
    )

    def __repr__(self) -> str:
        """Return a compact debug representation."""
        return f"<Article(id={self.id}, title={self.title[:50]}...)>"


class ArticleCategory(Base):
    """Association row linking an article to a category.

    The composite primary key is ``(article_id, category_id)``.
    """

    __tablename__ = "article_categories"

    article_id: Mapped[str] = mapped_column(
        ForeignKey("articles.id", ondelete="CASCADE"),
        primary_key=True,
    )
    category_id: Mapped[str] = mapped_column(
        ForeignKey("categories.id", ondelete="CASCADE"),
        primary_key=True,
    )

    __table_args__ = (
        Index("ix_article_categories_category_id", "category_id"),
    )
    confidence: Mapped[float] = mapped_column(default=1.0, nullable=False)
    assigned_by: Mapped[str] = mapped_column(String(20), default="ai", nullable=False)
    assigned_at: Mapped[Any] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    article = relationship("Article", back_populates="categories")
    category = relationship("Category", back_populates="article_categories")

    def __repr__(self) -> str:
        """Return a compact debug representation."""
        return f"<ArticleCategory(article={self.article_id}, category={self.category_id}, confidence={self.confidence})>"
