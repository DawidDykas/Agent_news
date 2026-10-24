from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id, get_db
from app.schemas.article import ArticleFeedItem, ArticleFeedResponse
from app.services.article_service import ArticleService

router = APIRouter(prefix="/feed", tags=["feed"])


def get_article_service(db: Session = Depends(get_db)) -> ArticleService:
    from app.services.article_service import ArticleService

    return ArticleService(db)


@router.get("", response_model=ArticleFeedResponse)
def get_personalized_feed(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    category_id: Optional[UUID] = None,
    user_id: str = Depends(get_current_user_id),
    service: ArticleService = Depends(lambda db: ArticleService(db)),
    db: Session = Depends(get_db),
):
    page = service.get_feed(
        user_id=user_id,
        limit=limit,
        offset=offset,
        category_id=category_id,
    )
    return ArticleFeedResponse(
        items=page.items,
        total=page.total,
        limit=page.limit,
        offset=page.offset,
    )
