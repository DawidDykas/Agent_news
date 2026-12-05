"""Schemas for AI processing and summary endpoints."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ArticleProcessRequest(BaseModel):
    """Request body for queueing article processing."""

    provider: str | None = None
    model: str | None = None


class ArticleProcessResponse(BaseModel):
    """Task handle returned when processing is queued."""

    task_id: str
    status: str
    message: str


class ArticleProcessStatus(BaseModel):
    """Current Celery task status and optional result."""

    task_id: str
    status: str
    result: object | None = None
    traceback: str | None = None


class SummaryRegenerateRequest(BaseModel):
    """Optional provider and model overrides for summary regeneration."""

    provider: str | None = None
    model: str | None = None


class SummaryResponse(BaseModel):
    """Task handle returned when summary regeneration is queued."""

    task_id: str
    status: str
    message: str


class SummaryRead(BaseModel):
    """Stored summary with model metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    article_id: UUID
    model_provider: str
    model_name: str
    summary_text: str
    key_points: list[str]
    sentiment: str
    tokens_used: int | None = None
    processing_time_ms: int | None = None
    created_at: datetime
