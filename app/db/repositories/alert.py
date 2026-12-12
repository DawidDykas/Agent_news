"""Alert queries and resolution helpers."""

import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.alert import Alert, AlertSeverity, AlertType
from app.db.models.source import Source
from app.db.repositories.base import BaseRepository

logger = logging.getLogger(__name__)


class AlertRepository(BaseRepository[Alert]):
    """Data access helpers for alerts."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to a session."""
        super().__init__(session, Alert)

    def list_with_filters(
        self,
        *,
        offset: int = 0,
        limit: int = 100,
        source_id: str | None = None,
        alert_type: AlertType | None = None,
        severity: AlertSeverity | None = None,
        is_resolved: bool | None = None,
        order_by: str | None = None,
    ) -> tuple[list[Alert], int]:
        """Return one page of alerts and the total count.

        :param offset: Number of rows to skip.
        :param limit: Maximum rows to return.
        :param source_id: Optional source filter.
        :param alert_type: Optional alert-type filter.
        :param severity: Optional severity filter.
        :param is_resolved: Optional resolved-state filter.
        :param order_by: Optional column name; defaults to creation time.
        :returns: Tuple ``(items, total)``.
        :rtype: tuple[list[Alert], int]
        """
        stmt = select(Alert)

        if source_id:
            stmt = stmt.where(Alert.source_id == source_id)
        if alert_type:
            stmt = stmt.where(Alert.alert_type == alert_type)
        if severity:
            stmt = stmt.where(Alert.severity == severity)
        if is_resolved is not None:
            stmt = stmt.where(Alert.is_resolved == is_resolved)

        order_column = getattr(Alert, order_by, None) if order_by else Alert.created_at
        if order_column is not None:
            stmt = stmt.order_by(order_column.desc())

        return self.paginate_statement(stmt, offset=offset, limit=limit)

    def source_names(self, source_ids: list) -> dict:
        """Resolve source identifiers to names for a page of alerts.

        :param source_ids: Source identifiers to resolve.
        :returns: Mapping of source id to name.
        :rtype: dict
        """
        ids = [source_id for source_id in source_ids if source_id]
        if not ids:
            return {}
        stmt = select(Source.id, Source.name).where(Source.id.in_(ids))
        return dict(self.session.execute(stmt).all())

    def get_unresolved_count(self, source_id: str | None = None) -> int:
        """Count unresolved alerts, optionally for one source.

        :param source_id: Optional source filter.
        :returns: Number of unresolved alerts.
        :rtype: int
        """
        stmt = select(func.count(Alert.id)).where(Alert.is_resolved.is_(False))
        if source_id:
            stmt = stmt.where(Alert.source_id == source_id)
        return self.session.execute(stmt).scalar_one()

    def mark_resolved(self, alert_id: str) -> Alert | None:
        """Mark an alert as resolved and set its resolution timestamp.

        :param alert_id: Alert identifier.
        :returns: Updated alert or ``None`` when missing.
        :rtype: Alert | None
        """
        alert = self.get(alert_id)
        if alert:
            alert.is_resolved = True
            alert.resolved_at = func.now()
            self.session.flush()
        return alert

    def create_alert(
        self,
        *,
        alert_type: AlertType,
        severity: AlertSeverity,
        message: str,
        source_id: str | None = None,
    ) -> Alert:
        """Insert an alert unless an identical one is already unresolved.

        A recurring failure must not pile up one row per article, so an
        identical unresolved alert (same type, severity, message and source)
        is returned instead of inserting a duplicate.

        :param alert_type: Alert category.
        :param severity: Alert severity.
        :param message: Human-readable description.
        :param source_id: Optional related source.
        :returns: Persisted or already-open alert.
        :rtype: Alert
        """
        existing = self.session.execute(
            select(Alert).where(
                Alert.alert_type == alert_type,
                Alert.severity == severity,
                Alert.message == message,
                Alert.is_resolved.is_(False),
                Alert.source_id.is_(None) if source_id is None else Alert.source_id == source_id,
            ).limit(1),
        ).scalars().first()
        if existing is not None:
            logger.debug(
                "Reusing unresolved %s alert %s for source %s",
                alert_type,
                existing.id,
                source_id,
            )
            return existing

        return self.create(
            alert_type=alert_type,
            severity=severity,
            message=message,
            source_id=source_id,
        )
