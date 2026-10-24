from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_category_service
from app.schemas.category import CategoryCreate, CategoryListItem, CategoryRead, CategoryUpdate

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryListItem])
def list_categories(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    is_active: bool | None = None,
    search: str | None = None,
    order_by: str | None = None,
    service=Depends(get_category_service),
):
    page = service.list_categories(
        limit=limit,
        offset=offset,
        is_active=is_active,
        search=search,
        order_by=order_by,
    )
    return page.items


@router.post("", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
def create_category(
    data: CategoryCreate,
    service=Depends(get_category_service),
):
    return service.create_category(data)


@router.get("/{category_id}", response_model=CategoryRead)
def get_category(
    category_id: UUID,
    service=Depends(get_category_service),
):
    return service.get_category(category_id)


@router.patch("/{category_id}", response_model=CategoryRead)
def update_category(
    category_id: UUID,
    data: CategoryUpdate,
    service=Depends(get_category_service),
):
    return service.update_category(category_id, data)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(
    category_id: UUID,
    service=Depends(get_category_service),
) -> None:
    service.delete_category(category_id)


@router.post("/seed", response_model=list[CategoryRead])
def seed_categories(
    service=Depends(get_category_service),
):
    return service.seed_default_categories()
