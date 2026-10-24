from collections.abc import Generator

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.session import get_session
from app.services.alert_service import AlertService
from app.services.category_service import CategoryService
from app.services.source_service import SourceService


def get_db() -> Generator[Session, None, None]:
    yield from get_session()


def get_settings_dependency() -> Settings:
    return get_settings()


def get_source_service(db: Session = Depends(get_db)) -> SourceService:
    return SourceService(db)


def get_category_service(db: Session = Depends(get_db)) -> CategoryService:
    return CategoryService(db)


def get_alert_service(db: Session = Depends(get_db)) -> AlertService:
    return AlertService(db)


def get_current_user_id(request: Request) -> str:
    return request.headers.get("X-User-ID", "anonymous")


def get_pagination_params(limit: int = 20, offset: int = 0) -> "PageParams":
    from app.core.pagination import PageParams

    return PageParams(limit=limit, offset=offset)
