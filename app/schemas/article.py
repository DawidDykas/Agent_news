"""Schemas for the article feed and article details."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ArticleFeedItem(BaseModel):
    """Feed row with the latest summary metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    url: str
    source_id: UUID
    source_name: str | None = None
    summary: str | None = None
    key_points: Sequence[str] = []
    sentiment: str | None = None
    published_at: datetime | None = None
    fetched_at: datetime
    categories: Sequence[str] = []


class ArticleDetail(ArticleFeedItem):
    """Full article payload including body and source metadata."""

    content: str | None = None
    author: str | None = None
    language: str = "pl"
    word_count: int | None = None


class ArticleFeedResponse(BaseModel):
    """Paginated feed response."""

    items: Sequence[ArticleFeedItem]
    total: int
    limit: int
    offset: int

    @property
    def page(self) -> int:
        """Return the one-based page number.

        :returns: Current page number.
        :rtype: int
        """
        return (self.offset // self.limit) + 1 if self.limit else 1

    @property
    def pages(self) -> int:
        """Return the total number of pages.

        :returns: Page count; zero when ``limit`` is zero.
        :rtype: int
        """
        if self.limit == 0:
            return 0
        return (self.total + self.limit - 1) // self.limit

    @property
    def has_next(self) -> bool:
        """Report whether another page follows.

        :returns: ``True`` when more items exist.
        :rtype: bool
        """
        return self.offset + self.limit < self.total

    @property
    def has_prev(self) -> bool:
        """Report whether a previous page exists.

        :returns: ``True`` when the offset is greater than zero.
        :rtype: bool
        """
        return self.offset > 0
