"""Schemas for source management and source testing."""

from datetime import datetime
from uuid import UUID

from pydantic import Field, HttpUrl, field_validator

from app.db.models.source import SourceStatus, SourceType
from app.schemas.common import BaseSchema, TimestampMixin


class SourceBase(BaseSchema):
    """Shared source fields."""

    name: str = Field(..., min_length=1, max_length=255)
    url: HttpUrl
    source_type: SourceType = SourceType.RSS
    category: str | None = Field(None, max_length=100)
    fetch_interval_minutes: int = Field(default=60, ge=1, le=10080)
    headers: dict | None = None
    selectors: dict | None = None


class SourceCreate(SourceBase):
    """Payload for creating a source."""

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: HttpUrl) -> HttpUrl:
        """Reject non-HTTP(S) URLs.

        :param v: Parsed URL.
        :returns: The unchanged URL.
        :rtype: HttpUrl
        :raises ValueError: If the scheme is not HTTP or HTTPS.
        """
        if v.scheme not in ("http", "https"):
            raise ValueError("URL must be http or https")
        return v


class SourceUpdate(BaseSchema):
    """Partial source update payload."""

    name: str | None = Field(None, min_length=1, max_length=255)
    url: HttpUrl | None = None
    source_type: SourceType | None = None
    category: str | None = Field(None, max_length=100)
    fetch_interval_minutes: int | None = Field(None, ge=1, le=10080)
    headers: dict | None = None
    selectors: dict | None = None
    status: SourceStatus | None = None


class SourceRead(SourceBase, TimestampMixin):
    """Persisted source with fetch-health fields."""

    id: UUID
    status: SourceStatus
    last_fetched_at: datetime | None = None
    last_success_at: datetime | None = None
    last_error: str | None = None
    consecutive_failures: int
    max_failures_before_alert: int


class SourceListItem(BaseSchema):
    """Compact source row for listings."""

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
    """Payload for testing a source URL."""

    url: HttpUrl
    source_type: SourceType = SourceType.RSS
    headers: dict | None = None
    selectors: dict | None = None


class SourceTestResult(BaseSchema):
    """Result of a source connectivity test."""

    success: bool
    status_code: int | None = None
    content_type: str | None = None
    content_length: int | None = None
    error: str | None = None
    preview: str | None = None
