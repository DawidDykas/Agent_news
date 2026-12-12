"""Article listing, detail and deletion endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.article import ArticleDetail, ArticleFeedItem
from app.services.article_service import ArticleService

router = APIRouter(prefix="/articles", tags=["articles"])


def get_article_service(db: Session = Depends(get_db)) -> ArticleService:
    """Build an article service bound to the request session.

    :param db: Request-scoped session.
    :returns: Article service.
    :rtype: ArticleService
    """
    return ArticleService(db)


@router.get("", response_model=list[ArticleFeedItem])
def list_articles(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    search: str | None = None,
    category: str | None = None,
    date_filter: str | None = None,
    service: ArticleService = Depends(get_article_service),
) -> list[ArticleFeedItem]:
    """List every article, newest first, with optional filters.

    :param limit: Maximum rows to return.
    :param offset: Number of rows to skip.
    :param search: Optional case-insensitive title fragment.
    :param category: Optional category identifier.
    :param date_filter: Optional ``Nd`` window such as ``7d``.
    :param service: Article service dependency.
    :returns: Article items.
    :rtype: list[ArticleFeedItem]
    :raises HTTPException: If a filter value is malformed.
    """
    try:
        items, _ = service.list_articles(
            limit=limit,
            offset=offset,
            search=search,
            category=category,
            date_filter=date_filter,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return [service._to_feed_item(item) for item in items]


@router.get("/{article_id}", response_model=ArticleDetail)
def get_article(
    article_id: UUID,
    service: ArticleService = Depends(get_article_service),
) -> ArticleDetail:
    """Return one article with its full content.

    :param article_id: Article identifier.
    :param service: Article service dependency.
    :returns: Article detail.
    :rtype: ArticleDetail
    """
    return service.get_article_detail(article_id)


@router.delete("/{article_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_article(
    article_id: UUID,
    service: ArticleService = Depends(get_article_service),
) -> None:
    """Delete one article.

    :param article_id: Article identifier.
    :param service: Article service dependency.
    """
    service.delete_article(article_id)
