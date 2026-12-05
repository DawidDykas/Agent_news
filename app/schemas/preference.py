"""Schemas for user category preferences."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class UserPreferenceBase(BaseModel):
    """Shared preference fields."""

    model_config = ConfigDict(from_attributes=True)

    category_id: UUID
    weight: float = Field(default=1.0, ge=0.0, le=10.0)


class UserPreferenceCreate(UserPreferenceBase):
    """Payload for creating a preference."""

    pass


class UserPreferenceUpdate(BaseModel):
    """Payload for changing a preference weight."""

    weight: float = Field(ge=0.0, le=10.0)


class UserPreferenceRead(UserPreferenceBase):
    """Persisted preference."""

    id: UUID
    user_id: str
    created_at: datetime


class UserPreferenceListItem(BaseModel):
    """Preference row with an optional category name."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: str
    category_id: UUID
    category_name: str | None = None
    weight: float
    created_at: datetime
