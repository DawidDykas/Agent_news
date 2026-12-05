"""Schemas for system alerts."""

from datetime import datetime
from uuid import UUID

from app.db.models.alert import AlertSeverity, AlertType
from app.schemas.common import BaseSchema, TimestampMixin


class AlertBase(BaseSchema):
    """Shared alert fields."""

    alert_type: AlertType
    severity: AlertSeverity = AlertSeverity.WARNING
    message: str
    source_id: UUID | None = None


class AlertCreate(AlertBase):
    """Payload for creating an alert."""

    pass


class AlertRead(AlertBase, TimestampMixin):
    """Persisted alert."""

    id: UUID
    is_resolved: bool
    resolved_at: datetime | None = None


class AlertListItem(BaseSchema):
    """Compact alert row with an optional source name."""

    id: UUID
    alert_type: AlertType
    severity: AlertSeverity
    message: str
    source_id: UUID | None
    source_name: str | None = None
    is_resolved: bool
    created_at: datetime
    resolved_at: datetime | None


class AlertResolveRequest(BaseSchema):
    """Empty request body used when resolving an alert."""

    pass
