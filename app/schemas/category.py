"""Schemas for category management."""

from uuid import UUID

from pydantic import Field

from app.schemas.common import BaseSchema, TimestampMixin


class CategoryBase(BaseSchema):
    """Shared category fields."""

    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None
    keywords: list[str] = Field(default_factory=list)
    color: str | None = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$")
    icon: str | None = Field(None, max_length=50)
    processing_interval_minutes: int = Field(default=60, ge=5, le=10080)
    processing_priority: int = Field(default=5, ge=0, le=10)


class CategoryCreate(CategoryBase):
    """Payload for creating a category."""

    pass


class CategoryUpdate(BaseSchema):
    """Partial category update payload."""

    name: str | None = Field(None, min_length=1, max_length=100)
    description: str | None = None
    keywords: list[str] | None = None
    color: str | None = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$")
    icon: str | None = Field(None, max_length=50)
    is_active: bool | None = None
    processing_interval_minutes: int | None = Field(None, ge=5, le=10080)
    processing_priority: int | None = Field(None, ge=0, le=10)


class CategoryRead(CategoryBase, TimestampMixin):
    """Persisted category."""

    id: UUID
    is_active: bool


class CategoryListItem(BaseSchema):
    """Compact category row with optional article count."""

    id: UUID
    name: str
    description: str | None
    keywords: list[str]
    color: str | None
    icon: str | None
    is_active: bool
    article_count: int = 0
    processing_interval_minutes: int = 60
    processing_priority: int = 5
