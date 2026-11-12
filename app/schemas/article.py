from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ArticleFeedItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    url: str
    source_id: UUID
    summary: str | None = None
    key_points: Sequence[str] = []
    sentiment: str | None = None
    published_at: datetime | None = None
    fetched_at: datetime
    categories: Sequence[str] = []


class ArticleDetail(ArticleFeedItem):
    content: str | None = None
    author: str | None = None
    language: str = "pl"
    word_count: int | None = None


class ArticleFeedResponse(BaseModel):
    items: Sequence[ArticleFeedItem]
    total: int
    limit: int
    offset: int

    @property
    def page(self) -> int:
        return (self.offset // self.limit) + 1 if self.limit else 1

    @property
    def pages(self) -> int:
        if self.limit == 0:
            return 0
        return (self.total + self.limit - 1) // self.limit

    @property
    def has_next(self) -> bool:
        return self.offset + self.limit < self.total

    @property
    def has_prev(self) -> bool:
        return self.offset > 0
