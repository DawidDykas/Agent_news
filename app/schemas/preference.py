from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class UserPreferenceBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    category_id: UUID
    weight: float = Field(default=1.0, ge=0.0, le=10.0)


class UserPreferenceCreate(UserPreferenceBase):
    pass


class UserPreferenceUpdate(BaseModel):
    weight: float = Field(ge=0.0, le=10.0)


class UserPreferenceRead(UserPreferenceBase):
    id: UUID
    user_id: str
    created_at: datetime


class UserPreferenceListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: str
    category_id: UUID
    category_name: str | None = None
    weight: float
    created_at: datetime
