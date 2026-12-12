"""SQLAlchemy ORM models exported for metadata registration."""

from app.db.models.alert import Alert, AlertSeverity, AlertType
from app.db.models.app_setting import AppSetting
from app.db.models.article import Article, ArticleCategory
from app.db.models.category import Category
from app.db.models.category_summary import CategorySummary
from app.db.models.processing_log import ProcessingLog
from app.db.models.report_schedule import ReportSchedule
from app.db.models.source import Source, SourceStatus, SourceType
from app.db.models.summary import Summary, UserPreference
from app.db.models.user import User

__all__ = [
    "Source",
    "SourceType",
    "SourceStatus",
    "Category",
    "CategorySummary",
    "Article",
    "ArticleCategory",
    "Alert",
    "AlertType",
    "AlertSeverity",
    "ProcessingLog",
    "Summary",
    "UserPreference",
    "User",
    "AppSetting",
    "ReportSchedule",
]
