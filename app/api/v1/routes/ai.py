"""AI processing, model discovery and task-status endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.ai import (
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
    provider: str | None = Query(None),
    model: str | None = Query(None),
    force: bool = Query(False),
):
    """Queue AI processing for one article.

    :param article_id: Article identifier.
    :param provider: Optional provider override from the query string.
    :param model: Optional model override from the query string.
    :param force: Reprocess even when a summary already exists.
    :returns: Queued task handle.
    :rtype: ArticleProcessResponse
    :raises HTTPException: If the article is missing or the AI provider is unusable.
    """
    from app.db.models import AppSetting, Article
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        if db.get(Article, article_id) is None:
            raise HTTPException(status_code=404, detail="Artykuł nie istnieje")
        saved_settings = {
            item.key: item.value for item in db.execute(select(AppSetting)).scalars().all()
        }
    finally:
        db.close()
    _validate_ai_configuration(db, saved_settings)
    task = process_article.delay(str(article_id), force=force)
    return ArticleProcessResponse(
        task_id=task.id,
        status="queued",
        message="Article processing queued",
    )


@router.post("/test-process/{article_id}", response_class=HTMLResponse)
def test_article_processing(article_id: UUID):
    """Run article processing synchronously and return rendered summary HTML.

    :param article_id: Article identifier.
    :returns: HTML fragment with the summary and key points.
    :rtype: HTMLResponse
    :raises HTTPException: If the article is missing or processing fails.
    """
    from app.workers.tasks.ai import _process_article_async
    from app.db.models import Article, Summary
    from app.db.session import SessionLocal
    from html import escape
    import asyncio

    try:
        asyncio.run(_process_article_async(str(article_id), force=True))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    db = SessionLocal()
    try:
        article = db.get(Article, article_id)
        summary = db.execute(
            select(Summary)
            .where(Summary.article_id == str(article_id))
            .order_by(Summary.created_at.desc()),
        ).scalars().first()
        if article is None or summary is None:
            raise HTTPException(status_code=404, detail="Nie znaleziono wygenerowanego streszczenia")

        summary_text = escape(summary.summary_text).replace("\n", "<br>")
        key_points = "".join(
            f"<li>{escape(point)}</li>" for point in (summary.key_points or [])
        )
        return HTMLResponse(
            content=(
                '<h2 class="font-semibold text-lg">Podsumowanie</h2>'
                f'<p class="mt-2 text-gray-700 whitespace-pre-wrap">{summary_text}</p>'
                f'<ul class="mt-3 list-disc list-inside text-gray-600">{key_points}</ul>'
            ),
        )
    finally:
        db.close()


@router.post("/category-summaries")
def trigger_category_summaries(
    period: str = Query("24h", pattern="^(24h|7d)$"),
    force: bool = Query(False),
):
    """Queue category summary generation.

    :param period: Summary window, ``24h`` or ``7d``.
    :param force: Regenerate even when the article set is unchanged.
    :returns: Task identifier and queue status.
    :rtype: dict
    """
    from app.workers.tasks.ai import generate_category_summaries

    task = generate_category_summaries.delay(period, force=force)
    return {"task_id": task.id, "status": "queued", "period": period, "force": force}


@router.post("/report")
def trigger_email_report(
    recipient: str | None = None,
    period: str = Query("24h", pattern="^(24h|7d)$"),
):
    """Queue an e-mail report.

    :param recipient: Optional recipient override.
    :param period: Summary window, ``24h`` or ``7d``.
    :returns: Task identifier and queue status.
    :rtype: dict
    """
    from app.workers.tasks.ai import send_report_email

    task = send_report_email.delay(recipient, period)
    return {"task_id": task.id, "status": "queued", "recipient": recipient}


@router.post(
    "/process-batch", response_model=ArticleProcessResponse, status_code=status.HTTP_202_ACCEPTED,
)
def trigger_batch_processing(
    limit: int = Query(50, ge=1, le=200),
):
    """Queue batch processing for unsummarized articles.

    :param limit: Maximum articles to queue.
    :returns: Queued task handle.
    :rtype: ArticleProcessResponse
    :raises HTTPException: If the AI provider is unusable.
    """
    from app.workers.tasks.ai import process_unprocessed_articles
    from app.db.models import AppSetting
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        saved_settings = {
            item.key: item.value for item in db.execute(select(AppSetting)).scalars().all()
        }
        _validate_ai_configuration(db, saved_settings)
    finally:
        db.close()
    task = process_unprocessed_articles.delay(limit)
    return ArticleProcessResponse(
        task_id=task.id,
        status="queued",
        message=f"Batch processing queued for up to {limit} articles",
    )


def _validate_ai_configuration(db: Session, saved_settings: dict[str, str]) -> None:
    """Validate provider settings before queueing work.

    :param db: Session retained for future configuration lookups.
    :param saved_settings: Runtime settings loaded from the database.
    :raises HTTPException: If the Ollama model or endpoint is unavailable.
    """
    from app.config import get_settings
    import httpx

    settings = get_settings()
    provider = saved_settings.get("ai.default_provider", settings.ai.default_provider)
    model = saved_settings.get("ai.default_model", settings.ai.default_model)
    ollama_url = saved_settings.get("ai.ollama_base_url", settings.ai.ollama_base_url)
    if provider != "ollama":
        return
    try:
        response = httpx.get(f"{ollama_url.rstrip('/')}/api/tags", timeout=5.0)
        response.raise_for_status()
        models = response.json().get("models", [])
        if not any(item.get("name", "").split(":", 1)[0] == model.split(":", 1)[0] for item in models):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    f"Model Ollama '{model}' nie jest pobrany. "
                    "Pobierz go w Ustawieniach albo wybierz dostępny model."
                ),
            )
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Nie można zweryfikować Ollama: {exc}",
        ) from exc


@router.get("/task/{task_id}", response_model=ArticleProcessStatus)
def get_task_status(
    task_id: str,
):
    """Return the status of an asynchronous task.

    :param task_id: Celery task identifier.
    :returns: Task status, result and traceback when failed.
    :rtype: ArticleProcessStatus
    """
    from app.workers.celery_app import celery_app

    result = celery_app.AsyncResult(task_id)

    return ArticleProcessStatus(
        task_id=task_id,
        status=result.status,
        result=result.result if result.successful() else None,
        traceback=result.traceback if result.failed() else None,
    )


@router.get("/queue-status")
def get_processing_queue_status():
    """Count articles that still have no summary.

    :returns: Mapping with a ``remaining`` count.
    :rtype: dict
    """
    from app.db.models import Article
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        remaining = db.query(Article).filter(Article.summary.is_(None)).count()
        return {"remaining": remaining}
    finally:
        db.close()


@router.post("/regenerate-summary/{article_id}", response_model=SummaryResponse)
def regenerate_article_summary(
    article_id: UUID,
    request: SummaryRegenerateRequest,
    db: Session = Depends(get_db),
):
    """Queue summary regeneration for one article.

    :param article_id: Article identifier.
    :param request: Optional provider and model overrides.
    :param db: Request-scoped session.
    :returns: Queued task handle.
    :rtype: SummaryResponse
    """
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


@router.get("/test-ollama")
def test_ollama_connection(url: str | None = Query(None, max_length=500)):
    """Check whether an Ollama endpoint is reachable and list its models.

    :param url: Optional endpoint override.
    :returns: Connectivity result with models and model availability.
    :rtype: dict
    """
    import httpx

    from app.config import get_settings

    settings = get_settings()
    base = (url or settings.ai.ollama_base_url).rstrip("/")
    try:
        with httpx.Client(timeout=5.0, follow_redirects=True) as client:
            response = client.get(f"{base}/api/tags")
            response.raise_for_status()
            payload = response.json()
    except Exception as exc:  # noqa: BLE001
        return {"success": False, "url": base, "error": str(exc) or exc.__class__.__name__}

    models = [m.get("name", "") for m in payload.get("models", [])]
    model = settings.ai.default_model
    return {
        "success": True,
        "url": base,
        "models": models,
        "model": model,
        "model_available": any(m.split(":")[0] == model for m in models),
    }


def _ollama_url(url: str | None) -> str:
    """Resolve the Ollama base URL.

    :param url: Optional explicit URL.
    :returns: URL without a trailing slash.
    :rtype: str
    """
    from app.config import get_settings

    return (url or get_settings().ai.ollama_base_url).rstrip("/")


@router.get("/ollama/models")
def list_ollama_models(url: str | None = Query(None, max_length=500)):
    """List models exposed by an Ollama endpoint.

    :param url: Optional endpoint override.
    :returns: Model list or an error payload.
    :rtype: dict
    """
    import httpx

    base = _ollama_url(url)
    try:
        response = httpx.get(f"{base}/api/tags", timeout=10.0)
        response.raise_for_status()
        return {"success": True, "url": base, "models": response.json().get("models", [])}
    except (httpx.HTTPError, ValueError) as exc:
        return {"success": False, "url": base, "models": [], "error": str(exc)}


@router.get("/opencode/models")
def list_opencode_models(
    url: str | None = Query(None, max_length=500),
):
    """List models exposed by the OpenCode inference endpoint.

    :param url: Optional endpoint override.
    :returns: Model list or an error payload.
    :rtype: dict
    """
    import httpx
    import os

    from app.config import get_settings

    settings = get_settings()
    base = (url or settings.ai.opencode_base_url or os.getenv("OPENCODE_BASE_URL", "")).rstrip("/")
    key = (
        settings.ai.opencode_api_key.get_secret_value()
        if settings.ai.opencode_api_key
        else os.getenv("OPENCODE_API_KEY", "")
    )
    if not base or not key:
        return {"success": False, "url": base, "models": [], "error": "OpenCode URL i klucz API są wymagane"}
    try:
        response = httpx.get(
            f"{base}/models",
            headers={"Authorization": f"Bearer {key}"},
            timeout=10.0,
        )
        response.raise_for_status()
        payload = response.json()
        models = payload.get("data", payload.get("models", []))
        return {"success": True, "url": base, "models": models}
    except (httpx.HTTPError, ValueError) as exc:
        return {"success": False, "url": base, "models": [], "error": str(exc)}


@router.post("/ollama/models/pull")
def pull_ollama_model(
    model: str = Query(..., min_length=1, max_length=200),
    url: str | None = Query(None, max_length=500),
):
    """Ask Ollama to pull a model.

    :param model: Model name to pull.
    :param url: Optional endpoint override.
    :returns: Result payload.
    :rtype: dict
    """
    import httpx

    base = _ollama_url(url)
    try:
        response = httpx.post(
            f"{base}/api/pull",
            json={"name": model, "stream": False},
            timeout=1800.0,
        )
        response.raise_for_status()
        return {"success": True, "url": base, "model": model, "message": "Model pobrany"}
    except (httpx.HTTPError, ValueError) as exc:
        return {"success": False, "url": base, "model": model, "error": str(exc)}


@router.delete("/ollama/models/{model:path}")
def delete_ollama_model(
    model: str,
    url: str | None = Query(None, max_length=500),
):
    """Ask Ollama to delete a local model.

    :param model: Model name to delete.
    :param url: Optional endpoint override.
    :returns: Result payload.
    :rtype: dict
    """
    import httpx

    base = _ollama_url(url)
    try:
        response = httpx.request(
            "DELETE",
            f"{base}/api/delete",
            json={"name": model},
            timeout=30.0,
        )
        response.raise_for_status()
        return {"success": True, "url": base, "model": model, "message": "Model usunięty"}
    except (httpx.HTTPError, ValueError) as exc:
        return {"success": False, "url": base, "model": model, "error": str(exc)}


@router.get("/providers")
def list_providers():
    """Return the static provider and model catalogue.

    :returns: Supported providers and defaults.
    :rtype: dict
    """
    return {
        "providers": [
            {"name": "openai", "models": ["gpt-4o", "gpt-4o-mini", "gpt-3.5-turbo"]},
            {"name": "anthropic", "models": ["claude-3-5-sonnet", "claude-3-haiku"]},
            {"name": "ollama", "models": ["llama3.1", "mistral", "codellama"]},
            {"name": "opencode", "models": []},
        ],
        "default": {
            "provider": "ollama",
            "model": "llama3.1",
        },
    }
