from uuid import UUID

from pydantic import Field

from app.schemas.common import BaseSchema, TimestampMixin


class CategoryBase(BaseSchema):
    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None
    keywords: list[str] = Field(default_factory=list)
    color: str | None = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$")
    icon: str | None = Field(None, max_length=50)


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseSchema):
    name: str | None = Field(None, min_length=1, max_length=100)
    description: str | None = None
    keywords: list[str] | None = None
    color: str | None = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$")
    icon: str | None = Field(None, max_length=50)
    is_active: bool | None = None


class CategoryRead(CategoryBase, TimestampMixin):
    id: UUID
    is_active: bool


class CategoryListItem(BaseSchema):
    id: UUID
    name: str
    description: str | None
    keywords: list[str]
    color: str | None
    icon: str | None
    is_active: bool
    article_count: int = 0
