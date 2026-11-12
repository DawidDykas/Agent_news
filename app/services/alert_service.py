from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.core.pagination import Page
from app.db.models.alert import Alert, AlertSeverity, AlertType
from app.db.repositories.alert import AlertRepository
from app.schemas.alert import AlertListItem, AlertRead


class AlertService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.repo = AlertRepository(session)

    def list_alerts(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        source_id: UUID | None = None,
        alert_type: AlertType | None = None,
        severity: AlertSeverity | None = None,
        is_resolved: bool | None = None,
        order_by: str | None = None,
    ) -> Page[AlertListItem]:
        items, total = self.repo.list_with_filters(
            offset=offset,
            limit=limit,
            source_id=str(source_id) if source_id else None,
            alert_type=alert_type,
            severity=severity,
            is_resolved=is_resolved,
            order_by=order_by,
        )

        schema_items = [
            AlertListItem(
                id=item.id,
                alert_type=item.alert_type,
                severity=item.severity,
                message=item.message,
                source_id=item.source_id,
                source_name=None,  # TODO: join source name
                is_resolved=item.is_resolved,
                created_at=item.created_at,
                resolved_at=item.resolved_at,
            )
            for item in items
        ]

        return Page(items=schema_items, total=total, limit=limit, offset=offset)

    def get_alert(self, alert_id: UUID) -> Alert:
        alert = self.repo.get(alert_id)
        if not alert:
            raise NotFoundError("Alert", alert_id)
        return alert

    def get_alert_read(self, alert_id: UUID) -> AlertRead:
        alert = self.get_alert(alert_id)
        return AlertRead.model_validate(alert)

    def create_alert(
        self,
        alert_type: AlertType,
        severity: AlertSeverity,
        message: str,
        source_id: UUID | None = None,
    ) -> AlertRead:
        alert = self.repo.create_alert(
            alert_type=alert_type,
            severity=severity,
            message=message,
            source_id=str(source_id) if source_id else None,
        )
        self.session.commit()
        return AlertRead.model_validate(alert)

    def resolve_alert(self, alert_id: UUID) -> AlertRead:
        self.get_alert(alert_id)
        resolved = self.repo.mark_resolved(alert_id)
        self.session.commit()
        return AlertRead.model_validate(resolved)

    def get_unresolved_count(self, source_id: UUID | None = None) -> int:
        return self.repo.get_unresolved_count(str(source_id) if source_id else None)
