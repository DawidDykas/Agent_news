"""User category preference endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id, get_db
from app.core.pagination import Page
from app.schemas.preference import (
    UserPreferenceCreate,
    UserPreferenceListItem,
    UserPreferenceRead,
    UserPreferenceUpdate,
)
from app.services.article_service import ArticleService
from app.services.preference_service import UserPreferenceService

router = APIRouter(prefix="/preferences", tags=["preferences"])


def get_preference_service(db: Session = Depends(get_db)) -> UserPreferenceService:
    """Build a preference service bound to the request session.

    :param db: Request-scoped session.
    :returns: Preference service.
    :rtype: UserPreferenceService
    """
    from app.services.preference_service import UserPreferenceService

    return UserPreferenceService(db)


def get_article_service(db: Session = Depends(get_db)):

    """Build an article service bound to the request session.

    :param db: Request-scoped session.
    :returns: Article service.
    :rtype: ArticleService
    """
    return ArticleService(db)


@router.get("", response_model=Page[UserPreferenceListItem])
def list_preferences(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    order_by: str = "weight",
    user_id: str = Depends(get_current_user_id),
    service=Depends(get_preference_service),
):
    """List the current user's preferences.

    :param limit: Maximum rows to return.
    :param offset: Number of rows to skip.
    :param order_by: Column name to sort by.
    :param user_id: User identifier resolved from ``X-User-ID``.
    :param service: Preference service dependency.
    :returns: Page of preference rows.
    :rtype: Page[UserPreferenceListItem]
    """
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
    """Create a preference for the current user.

    :param data: Preference creation payload.
    :param user_id: User identifier resolved from ``X-User-ID``.
    :param service: Preference service dependency.
    :returns: Created preference.
    :rtype: UserPreferenceRead
    """
    return service.create_preference(user_id=user_id, data=data)


@router.get("/categories", response_model=list[UUID])
def get_user_categories(
    user_id: str = Depends(get_current_user_id),
    service=Depends(get_preference_service),
):
    """Return the categories selected by the current user.

    :param user_id: User identifier resolved from ``X-User-ID``.
    :param service: Preference service dependency.
    :returns: Preferred category identifiers.
    :rtype: list[UUID]
    """
    return service.get_user_categories(user_id)


@router.get("/{category_id}", response_model=UserPreferenceRead)
def get_preference(
    category_id: UUID,
    user_id: str = Depends(get_current_user_id),
    service=Depends(get_preference_service),
):
    """Return one preference for the current user.

    :param category_id: Category identifier.
    :param user_id: User identifier resolved from ``X-User-ID``.
    :param service: Preference service dependency.
    :returns: Preference payload.
    :rtype: UserPreferenceRead
    """
    return service.get_preference(user_id=user_id, category_id=category_id)


@router.patch("/{category_id}", response_model=UserPreferenceRead)
def update_preference(
    category_id: UUID,
    data: UserPreferenceUpdate,
    user_id: str = Depends(get_current_user_id),
    service=Depends(get_preference_service),
):
    """Update a preference weight.

    :param category_id: Category identifier.
    :param data: New weight.
    :param user_id: User identifier resolved from ``X-User-ID``.
    :param service: Preference service dependency.
    :returns: Updated preference.
    :rtype: UserPreferenceRead
    """
    return service.update_preference(user_id=user_id, category_id=category_id, weight=data.weight)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_preference(
    category_id: UUID,
    user_id: str = Depends(get_current_user_id),
    service=Depends(get_preference_service),
) -> None:
    """Delete a preference.

    :param category_id: Category identifier.
    :param user_id: User identifier resolved from ``X-User-ID``.
    :param service: Preference service dependency.
    """
    service.delete_preference(user_id=user_id, category_id=category_id)

