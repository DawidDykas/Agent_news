"""Dashboard statistics endpoints."""

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.db.models import Alert, Article, Source, SourceStatus, Summary

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/stats")
def dashboard_stats(db: Session = Depends(get_db)) -> dict[str, int]:
    """Return dashboard counters for the last 24 hours.

    :param db: Request-scoped session.
    :returns: Counters for active sources, new articles, alerts and tokens.
    :rtype: dict[str, int]
    """
    since = datetime.now(UTC) - timedelta(hours=24)
    return {
        "active_sources": db.scalar(
            select(func.count(Source.id)).where(Source.status == SourceStatus.ACTIVE),
        )
        or 0,
        "articles_24h": db.scalar(
            select(func.count(Article.id)).where(Article.fetched_at >= since),
        )
        or 0,
        "unresolved_alerts": db.scalar(
            select(func.count(Alert.id)).where(Alert.is_resolved.is_(False)),
        )
        or 0,
        "ai_tokens": db.scalar(select(func.coalesce(func.sum(Summary.tokens_used), 0))) or 0,
    }


@router.get("/source-health")
def source_health(
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[dict]:
    """Return a compact health view of sources.

    :param limit: Maximum sources to return.
    :param db: Request-scoped session.
    :returns: Source health rows.
    :rtype: list[dict]
    """
    sources = db.scalars(
        select(Source).order_by(Source.status, Source.name).limit(limit),
    ).all()
    return [
        {
            "id": source.id,
            "name": source.name,
            "source_type": source.source_type,
            "category": source.category,
            "status": source.status,
            "consecutive_failures": source.consecutive_failures,
        }
        for source in sources
    ]


@router.get("/ai-usage")
def ai_usage(db: Session = Depends(get_db)) -> list[dict]:
    """Aggregate token usage by provider and model.

    :param db: Request-scoped session.
    :returns: Usage rows ordered by token count.
    :rtype: list[dict]
    """
    rows = db.execute(
        select(
            Summary.model_provider,
            Summary.model_name,
            func.coalesce(func.sum(Summary.tokens_used), 0).label("tokens"),
        )
        .group_by(Summary.model_provider, Summary.model_name)
        .order_by(func.sum(Summary.tokens_used).desc().nullslast()),
    ).all()
    return [
        {
            "provider": provider,
            "model": model,
            "tokens": tokens or 0,
        }
        for provider, model, tokens in rows
    ]
