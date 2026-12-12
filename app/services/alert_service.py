"""Alert listing and resolution business logic."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.core.pagination import Page
from app.db.models.alert import Alert, AlertSeverity, AlertType
from app.db.repositories.alert import AlertRepository
from app.schemas.alert import AlertListItem, AlertRead


class AlertService:
    """Coordinate alert queries, creation and resolution."""

    def __init__(self, session: Session) -> None:
        """Bind the service to a session and alert repository."""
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
        """Return one page of alerts with optional filters.

        :param limit: Maximum rows to return.
        :param offset: Number of rows to skip.
        :param source_id: Optional source filter.
        :param alert_type: Optional alert-type filter.
        :param severity: Optional severity filter.
        :param is_resolved: Optional resolved-state filter.
        :param order_by: Optional column name.
        :returns: Page of alert list items.
        :rtype: Page[AlertListItem]
        """
        items, total = self.repo.list_with_filters(
            offset=offset,
            limit=limit,
            source_id=str(source_id) if source_id else None,
            alert_type=alert_type,
            severity=severity,
            is_resolved=is_resolved,
            order_by=order_by,
        )

        source_names = self.repo.source_names([item.source_id for item in items])

        schema_items = [
            AlertListItem(
                id=item.id,
                alert_type=item.alert_type,
                severity=item.severity,
                message=item.message,
                source_id=item.source_id,
                source_name=source_names.get(item.source_id),
                is_resolved=item.is_resolved,
                created_at=item.created_at,
                resolved_at=item.resolved_at,
            )
            for item in items
        ]

        return Page(items=schema_items, total=total, limit=limit, offset=offset)

    def get_alert(self, alert_id: UUID) -> Alert:
        """Fetch an alert or raise when it does not exist.

        :param alert_id: Alert identifier.
        :returns: Alert instance.
        :rtype: Alert
        :raises NotFoundError: If the alert is missing.
        """
        alert = self.repo.get(alert_id)
        if not alert:
            raise NotFoundError("Alert", alert_id)
        return alert

    def get_alert_read(self, alert_id: UUID) -> AlertRead:
        """Fetch an alert as a response schema.

        :param alert_id: Alert identifier.
        :returns: Serialized alert.
        :rtype: AlertRead
        :raises NotFoundError: If the alert is missing.
        """
        alert = self.get_alert(alert_id)
        return AlertRead.model_validate(alert)

    def create_alert(
        self,
        alert_type: AlertType,
        severity: AlertSeverity,
        message: str,
        source_id: UUID | None = None,
    ) -> AlertRead:
        """Create and commit an alert.

        :param alert_type: Alert category.
        :param severity: Alert severity.
        :param message: Human-readable description.
        :param source_id: Optional related source.
        :returns: Persisted alert.
        :rtype: AlertRead
        """
        alert = self.repo.create_alert(
            alert_type=alert_type,
            severity=severity,
            message=message,
            source_id=str(source_id) if source_id else None,
        )
        self.session.commit()
        return AlertRead.model_validate(alert)

    def resolve_alert(self, alert_id: UUID) -> AlertRead:
        """Mark an alert as resolved and commit the change.

        :param alert_id: Alert identifier.
        :returns: Updated alert.
        :rtype: AlertRead
        :raises NotFoundError: If the alert is missing.
        """
        self.get_alert(alert_id)
        resolved = self.repo.mark_resolved(alert_id)
        self.session.commit()
        return AlertRead.model_validate(resolved)

    def get_unresolved_count(self, source_id: UUID | None = None) -> int:
        """Count unresolved alerts, optionally for one source.

        :param source_id: Optional source filter.
        :returns: Number of unresolved alerts.
        :rtype: int
        """
        return self.repo.get_unresolved_count(str(source_id) if source_id else None)
