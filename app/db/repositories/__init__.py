"""Repository classes for database access."""

from app.db.repositories.alert import AlertRepository
from app.db.repositories.base import BaseRepository
from app.db.repositories.category import CategoryRepository
from app.db.repositories.preference import UserPreferenceRepository
from app.db.repositories.source import SourceRepository

__all__ = [
    "BaseRepository",
    "SourceRepository",
    "CategoryRepository",
    "AlertRepository",
    "UserPreferenceRepository",
]
