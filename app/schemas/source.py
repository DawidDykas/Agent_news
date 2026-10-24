from datetime import datetime
from uuid import UUID

from pydantic import Field, HttpUrl, field_validator

from app.db.models.source import SourceStatus, SourceType
from app.schemas.common import BaseSchema, TimestampMixin


class SourceBase(BaseSchema):
    name: str = Field(..., min_length=1, max_length=255)
    url: HttpUrl
    source_type: SourceType = SourceType.RSS
    category: str | None = Field(None, max_length=100)
    fetch_interval_minutes: int = Field(default=60, ge=1, le=10080)
    headers: dict | None = None
    selectors: dict | None = None


class SourceCreate(SourceBase):
    @field_validator("url")
    @classmethod
    def validate_url(cls, v: HttpUrl) -> HttpUrl:
        if v.scheme not in ("http", "https"):
            raise ValueError("URL must be http or https")
        return v


class SourceUpdate(BaseSchema):
    name: str | None = Field(None, min_length=1, max_length=255)
    url: HttpUrl | None = None
    source_type: SourceType | None = None
    category: str | None = Field(None, max_length=100)
    fetch_interval_minutes: int | None = Field(None, ge=1, le=10080)
    headers: dict | None = None
    selectors: dict | None = None
    status: SourceStatus | None = None


class SourceRead(SourceBase, TimestampMixin):
    id: UUID
    status: SourceStatus
    last_fetched_at: datetime | None = None
    last_success_at: datetime | None = None
    last_error: str | None = None
    consecutive_failures: int
    max_failures_before_alert: int


class SourceListItem(BaseSchema):
    id: UUID
    name: str
    url: str
    source_type: SourceType
    category: str | None
    status: SourceStatus
    fetch_interval_minutes: int
    last_fetched_at: datetime | None
    last_success_at: datetime | None
    consecutive_failures: int
    max_failures_before_alert: int


class SourceTestRequest(BaseSchema):
    url: HttpUrl
    source_type: SourceType = SourceType.RSS
    headers: dict | None = None
    selectors: dict | None = None


class SourceTestResult(BaseSchema):
    success: bool
    status_code: int | None = None
    content_type: str | None = None
    content_length: int | None = None
    error: str | None = None
    preview: str | None = None
