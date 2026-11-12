from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.article import ArticleDetail, ArticleFeedItem
from app.services.article_service import ArticleService

router = APIRouter(prefix="/articles", tags=["articles"])


def get_article_service(db: Session = Depends(get_db)) -> ArticleService:
    return ArticleService(db)


@router.get("", response_model=list[ArticleFeedItem])
def list_articles(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    service: ArticleService = Depends(get_article_service),
) -> list[ArticleFeedItem]:
    items, _ = service.get_feed_articles("anonymous", limit=limit, offset=offset)
    return [service._to_feed_item(item) for item in items]


@router.get("/{article_id}", response_model=ArticleDetail)
def get_article(
    article_id: UUID,
    service: ArticleService = Depends(get_article_service),
) -> ArticleDetail:
    return service.get_article_detail(article_id)


@router.delete("/{article_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_article(
    article_id: UUID,
    service: ArticleService = Depends(get_article_service),
) -> None:
    service.delete_article(article_id)
