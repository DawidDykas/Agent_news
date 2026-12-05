"""Pydantic request and response schemas."""

from app.schemas.ai import (
    ArticleProcessRequest,
    ArticleProcessResponse,
    ArticleProcessStatus,
    SummaryRead,
    SummaryRegenerateRequest,
    SummaryResponse,
)
from app.schemas.alert import (
    AlertBase,
    AlertCreate,
    AlertListItem,
    AlertRead,
    AlertResolveRequest,
)
from app.schemas.category import (
    CategoryBase,
    CategoryCreate,
    CategoryListItem,
    CategoryRead,
    CategoryUpdate,
)
from app.schemas.common import BaseSchema, TimestampMixin
from app.schemas.preference import (
    UserPreferenceBase,
    UserPreferenceCreate,
    UserPreferenceListItem,
    UserPreferenceRead,
    UserPreferenceUpdate,
)
from app.schemas.source import (
    SourceBase,
    SourceCreate,
    SourceListItem,
    SourceRead,
    SourceTestRequest,
    SourceTestResult,
    SourceUpdate,
)

__all__ = [
    "BaseSchema",
    "TimestampMixin",
    "SourceBase",
    "SourceCreate",
    "SourceUpdate",
    "SourceRead",
    "SourceListItem",
    "SourceTestRequest",
    "SourceTestResult",
    "CategoryBase",
    "CategoryCreate",
    "CategoryUpdate",
    "CategoryRead",
    "CategoryListItem",
    "AlertBase",
    "AlertCreate",
    "AlertRead",
    "AlertListItem",
    "AlertResolveRequest",
    "ArticleProcessRequest",
    "ArticleProcessResponse",
    "ArticleProcessStatus",
    "SummaryRegenerateRequest",
    "SummaryResponse",
    "SummaryRead",
    "UserPreferenceBase",
    "UserPreferenceCreate",
    "UserPreferenceUpdate",
    "UserPreferenceRead",
    "UserPreferenceListItem",
]
