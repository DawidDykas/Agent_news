from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_alert_service
from app.db.models.alert import AlertSeverity, AlertType
from app.schemas.alert import AlertListItem, AlertRead, AlertResolveRequest

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=list[AlertListItem])
def list_alerts(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    source_id: UUID | None = None,
    alert_type: AlertType | None = None,
    severity: AlertSeverity | None = None,
    is_resolved: bool | None = None,
    order_by: str | None = None,
    service=Depends(get_alert_service),
):
    page = service.list_alerts(
        limit=limit,
        offset=offset,
        source_id=source_id,
        alert_type=alert_type,
        severity=severity,
        is_resolved=is_resolved,
        order_by=order_by,
    )
    return page.items


@router.get("/{alert_id}", response_model=AlertRead)
def get_alert(
    alert_id: UUID,
    service=Depends(get_alert_service),
):
    return service.get_alert(alert_id)


@router.post("/{alert_id}/resolve", response_model=AlertRead)
def resolve_alert(
    alert_id: UUID,
    _: AlertResolveRequest,
    service=Depends(get_alert_service),
):
    return service.resolve_alert(alert_id)


@router.get("/stats/unresolved-count")
def get_unresolved_count(
    source_id: UUID | None = None,
    service=Depends(get_alert_service),
):
    count = service.get_unresolved_count(source_id)
    return {"unresolved_count": count}
