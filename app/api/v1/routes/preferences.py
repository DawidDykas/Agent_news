from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id, get_db
from app.schemas.preference import (
    UserPreferenceCreate,
    UserPreferenceListItem,
    UserPreferenceRead,
    UserPreferenceUpdate,
)
from app.schemas.article import ArticleFeedItem, ArticleFeedResponse
from app.schemas.common import Page
from app.services.preference_service import UserPreferenceService
from app.services.article_service import ArticleService

router = APIRouter(prefix="/preferences", tags=["preferences"])


def get_preference_service(db: Session = Depends(get_db)) -> UserPreferenceService:
    from app.services.preference_service import UserPreferenceService

    return UserPreferenceService(db)


def get_article_service(db: Session = Depends(get_db)):
    from app.services.article_service import ArticleService

    return ArticleService(db)


@router.get("", response_model=Page[UserPreferenceListItem])
def list_preferences(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    order_by: str = "weight",
    user_id: str = Depends(get_current_user_id),
    service=Depends(get_preference_service),
):
    return service.list_preferences(
        user_id=user_id,
        limit=limit,
        offset=offset,
        order_by=order_by,
    )


@router.post("", response_model=UserPreferenceRead, status_code=status.HTTP_201_CREATED)
def create_preference(
    data: UserPreferenceCreate,
    user_id: str = Depends(get_current_user_id),
    service=Depends(get_preference_service),
):
    return service.create_preference(user_id=user_id, data=data)


@router.get("/{category_id}", response_model=UserPreferenceRead)
def get_preference(
    category_id: UUID,
    user_id: str = Depends(get_current_user_id),
    service=Depends(get_preference_service),
):
    return service.get_preference(user_id=user_id, category_id=category_id)


@router.patch("/{category_id}", response_model=UserPreferenceRead)
def update_preference(
    category_id: UUID,
    data: UserPreferenceUpdate,
    user_id: str = Depends(get_current_user_id),
    service=Depends(get_preference_service),
):
    return service.update_preference(user_id=user_id, category_id=category_id, weight=data.weight)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_preference(
    category_id: UUID,
    user_id: str = Depends(get_current_user_id),
    service=Depends(get_preference_service),
):
    service.delete_preference(user_id=user_id, category_id=category_id)


@router.get("/categories", response_model=list[UUID])
def get_user_categories(
    user_id: str = Depends(get_current_user_id),
    service=Depends(get_preference_service),
):
    return service.get_user_categories(user_id)
