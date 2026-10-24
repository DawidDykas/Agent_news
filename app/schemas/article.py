from typing import Optional, Sequence
from uuid import UUID
from pydantic import BaseModel, ConfigDict
from datetime import datetime


class ArticleFeedItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    url: str
    source_id: UUID
    summary: Optional[str] = None
    key_points: Sequence[str] = []
    sentiment: Optional[str] = None
    published_at: Optional[datetime] = None
    fetched_at: datetime
    categories: Sequence[str] = []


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
