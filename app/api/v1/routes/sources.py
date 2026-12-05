"""Source CRUD, testing and fetch-trigger endpoints."""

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
    """List sources with optional filters.

    :param limit: Maximum rows to return.
    :param offset: Number of rows to skip.
    :param is_active: Optional active-state filter.
    :param source_type: Optional protocol filter.
    :param status: Optional status filter.
    :param search: Optional case-insensitive name or URL fragment.
    :param category: Optional category filter.
    :param order_by: Optional column name.
    :param service: Source service dependency.
    :returns: Source list items.
    :rtype: list[SourceListItem]
    """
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
    """Create a source.

    :param data: Source creation payload.
    :param service: Source service dependency.
    :returns: Created source.
    :rtype: SourceRead
    """
    return service.create_source(data)


@router.get("/{source_id}", response_model=SourceRead)
def get_source(
    source_id: UUID,
    service=Depends(get_source_service),
):
    """Return one source.

    :param source_id: Source identifier.
    :param service: Source service dependency.
    :returns: Source payload.
    :rtype: SourceRead
    """
    return service.get_source(source_id)


@router.patch("/{source_id}", response_model=SourceRead)
def update_source(
    source_id: UUID,
    data: SourceUpdate,
    service=Depends(get_source_service),
):
    """Update a source.

    :param source_id: Source identifier.
    :param data: Partial update payload.
    :param service: Source service dependency.
    :returns: Updated source.
    :rtype: SourceRead
    """
    return service.update_source(source_id, data)


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_source(
    source_id: UUID,
    service=Depends(get_source_service),
) -> None:
    """Delete a source.

    :param source_id: Source identifier.
    :param service: Source service dependency.
    """
    service.delete_source(source_id)


@router.post("/{source_id}/toggle", response_model=SourceRead)
def toggle_source(
    source_id: UUID,
    service=Depends(get_source_service),
):
    """Switch a source between active and inactive.

    :param source_id: Source identifier.
    :param service: Source service dependency.
    :returns: Updated source.
    :rtype: SourceRead
    """
    return service.toggle_source(source_id)


@router.post("/test", response_model=SourceTestResult)
def test_source(
    request: SourceTestRequest,
    service=Depends(get_source_service),
):
    """Probe a source URL without saving it.

    :param request: URL and optional headers.
    :param service: Source service dependency.
    :returns: Connectivity result.
    :rtype: SourceTestResult
    """
    return service.validate_source(request)


@router.post("/{source_id}/fetch")
def trigger_source_fetch(
    source_id: UUID,
):
    """Queue an immediate fetch for one source.

    :param source_id: Source identifier.
    :returns: Task identifier and queue status.
    :rtype: dict
    """
    from app.workers.tasks.fetch import fetch_source

    task = fetch_source.delay(str(source_id), True)
    return {"task_id": task.id, "status": "queued", "message": "Pobieranie źródła rozpoczęte"}


@router.post("/fetch-all")
def trigger_fetch_all():
    """Queue a fetch for every active source.

    :returns: Task identifier and queue status.
    :rtype: dict
    """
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
    """Queue a trial fetch that does not persist articles.

    :param source_id: Source identifier.
    :returns: Task identifier and queue status.
    :rtype: dict
    """
    from app.workers.tasks.fetch import test_source_fetch

    task = test_source_fetch.delay(str(source_id))
    return {"task_id": task.id, "status": "queued", "message": "Testowe pobieranie rozpoczęte"}
