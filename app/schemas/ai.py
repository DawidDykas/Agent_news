from typing import Optional
from uuid import UUID
from pydantic import BaseModel, Field


class ArticleProcessRequest(BaseModel):
    provider: Optional[str] = None
    model: Optional[str] = None


class ArticleProcessResponse(BaseModel):
    task_id: str
    status: str
    message: str


class ArticleProcessStatus(BaseModel):
    task_id: str
    status: str
    result: Optional[dict] = None
    traceback: Optional[str] = None


class SummaryRegenerateRequest(BaseModel):
    provider: Optional[str] = None
    model: Optional[str] = None


class SummaryResponse(BaseModel):
    task_id: str
    status: str
    message: str


class SummaryRead(BaseModel):
    id: UUID
    article_id: UUID
    model_provider: str
    model_name: str
    summary_text: str
    key_points: list[str]
    sentiment: str
    tokens_used: Optional[int] = None
    processing_time_ms: Optional[int] = None
    created_at: str

    class Config:
        from_attributes = True
