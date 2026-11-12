from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_source_service
from app.db.models.source import SourceStatus, SourceType
from app.schemas.source import (
    SourceCreate,
    SourceListItem,
    SourceRead,
    SourceTestRequest,
    SourceTestResult,
    SourceUpdate,
)

router = APIRouter(prefix="/sources", tags=["sources"])


@router.get("", response_model=list[SourceListItem])
def list_sources(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    is_active: bool | None = None,
    source_type: SourceType | None = None,
    status: SourceStatus | None = None,
    search: str | None = None,
    category: str | None = None,
    order_by: str | None = None,
    service=Depends(get_source_service),
):
    page = service.list_sources(
        limit=limit,
        offset=offset,
        is_active=is_active,
        source_type=source_type,
        status=status,
        search=search,
        category=category,
        order_by=order_by,
    )
    return page.items


@router.post("", response_model=SourceRead, status_code=status.HTTP_201_CREATED)
def create_source(
    data: SourceCreate,
    service=Depends(get_source_service),
):
    return service.create_source(data)


@router.get("/{source_id}", response_model=SourceRead)
def get_source(
    source_id: UUID,
    service=Depends(get_source_service),
):
    return service.get_source(source_id)


@router.patch("/{source_id}", response_model=SourceRead)
def update_source(
    source_id: UUID,
    data: SourceUpdate,
    service=Depends(get_source_service),
):
    return service.update_source(source_id, data)


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_source(
    source_id: UUID,
    service=Depends(get_source_service),
) -> None:
    service.delete_source(source_id)


@router.post("/{source_id}/toggle", response_model=SourceRead)
def toggle_source(
    source_id: UUID,
    service=Depends(get_source_service),
):
    return service.toggle_source(source_id)


@router.post("/test", response_model=SourceTestResult)
def test_source(
    request: SourceTestRequest,
    service=Depends(get_source_service),
):
    return service.validate_source(request)


@router.post("/{source_id}/fetch")
def trigger_source_fetch(
    source_id: UUID,
):
    from app.workers.tasks.fetch import fetch_source

    task = fetch_source.delay(str(source_id), True)
    return {"task_id": task.id, "status": "queued", "message": "Pobieranie źródła rozpoczęte"}


@router.post("/fetch-all")
def trigger_fetch_all():
    from app.workers.tasks.fetch import fetch_all_active_sources

    task = fetch_all_active_sources.delay()
    return {
        "task_id": task.id,
        "status": "queued",
        "message": "Pobieranie wszystkich źródeł rozpoczęte",
    }


@router.post("/{source_id}/test-fetch")
def test_source_fetch(
    source_id: UUID,
):
    from app.workers.tasks.fetch import test_source_fetch

    task = test_source_fetch.delay(str(source_id))
    return {"task_id": task.id, "status": "queued", "message": "Testowe pobieranie rozpoczęte"}
