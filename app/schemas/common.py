"""Shared Pydantic base classes."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class BaseSchema(BaseModel):
    """Pydantic base enabling ORM attribute loading."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class TimestampMixin(BaseModel):
    """Creation and update timestamps shared by read schemas."""

    created_at: datetime
    updated_at: datetime
