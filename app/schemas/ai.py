from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ArticleProcessRequest(BaseModel):
    provider: str | None = None
    model: str | None = None


class ArticleProcessResponse(BaseModel):
    task_id: str
    status: str
    message: str


class ArticleProcessStatus(BaseModel):
    task_id: str
    status: str
    result: object | None = None
    traceback: str | None = None


class SummaryRegenerateRequest(BaseModel):
    provider: str | None = None
    model: str | None = None


class SummaryResponse(BaseModel):
    task_id: str
    status: str
    message: str


class SummaryRead(BaseModel):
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
