from datetime import datetime
from uuid import UUID

from app.db.models.alert import AlertSeverity, AlertType
from app.schemas.common import BaseSchema, TimestampMixin


class AlertBase(BaseSchema):
    alert_type: AlertType
    severity: AlertSeverity = AlertSeverity.WARNING
    message: str
    source_id: UUID | None = None


class AlertCreate(AlertBase):
    pass


class AlertRead(AlertBase, TimestampMixin):
    id: UUID
    is_resolved: bool
    resolved_at: datetime | None = None


class AlertListItem(BaseSchema):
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
    pass
