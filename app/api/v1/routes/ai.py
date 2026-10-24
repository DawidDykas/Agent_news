from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.ai import (
    ArticleProcessRequest,
    ArticleProcessResponse,
    ArticleProcessStatus,
    SummaryRegenerateRequest,
    SummaryResponse,
)
from app.workers.tasks.ai import process_article, regenerate_summary

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post(
    "/process/{article_id}",
    response_model=ArticleProcessResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def trigger_article_processing(
    article_id: UUID,
    provider: Optional[str] = Query(None),
    model: Optional[str] = Query(None),
):
    task = process_article.delay(str(article_id))
    return ArticleProcessResponse(
        task_id=task.id,
        status="queued",
        message="Article processing queued",
    )


@router.post(
    "/process-batch", response_model=ArticleProcessResponse, status_code=status.HTTP_202_ACCEPTED
)
def trigger_batch_processing(
    limit: int = Query(50, ge=1, le=200),
):
    from app.workers.tasks.ai import process_unprocessed_articles

    task = process_unprocessed_articles.delay(limit)
    return ArticleProcessResponse(
        task_id=task.id,
        status="queued",
        message=f"Batch processing queued for up to {limit} articles",
    )


@router.get("/task/{task_id}", response_model=ArticleProcessStatus)
def get_task_status(
    task_id: str,
):
    from app.workers.celery_app import celery_app

    result = celery_app.AsyncResult(task_id)

    return ArticleProcessStatus(
        task_id=task_id,
        status=result.status,
        result=result.result if result.ready() else None,
        traceback=result.traceback if result.failed() else None,
    )


@router.post("/regenerate-summary/{article_id}", response_model=SummaryResponse)
def regenerate_article_summary(
    article_id: UUID,
    request: SummaryRegenerateRequest,
    db: Session = Depends(get_db),
):
    task = regenerate_summary.delay(
        str(article_id),
        request.provider,
        request.model,
    )
    return SummaryResponse(
        task_id=task.id,
        status="queued",
        message="Summary regeneration queued",
    )


@router.get("/providers")
def list_providers():
    return {
        "providers": [
            {"name": "openai", "models": ["gpt-4o", "gpt-4o-mini", "gpt-3.5-turbo"]},
            {"name": "anthropic", "models": ["claude-3-5-sonnet", "claude-3-haiku"]},
            {"name": "ollama", "models": ["llama3.1", "mistral", "codellama"]},
        ],
        "default": {
            "provider": "ollama",
            "model": "llama3.1",
        },
    }
