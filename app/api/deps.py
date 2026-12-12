"""FastAPI dependencies for sessions, services, settings and identity."""

from collections.abc import Generator

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.pagination import PageParams
from app.db.session import get_session
from app.services.alert_service import AlertService
from app.services.category_service import CategoryService
from app.services.source_service import SourceService


def get_db() -> Generator[Session, None, None]:
    """Yield a database session for a request.

    :returns: Session generator.
    :rtype: Generator[Session, None, None]
    """
    yield from get_session()


def get_settings_dependency() -> Settings:
    """Return the cached application settings.

    :returns: Application settings.
    :rtype: Settings
    """
    return get_settings()


def get_source_service(db: Session = Depends(get_db)) -> SourceService:
    """Build a source service bound to the request session.

    :param db: Request-scoped session.
    :returns: Source service.
    :rtype: SourceService
    """
    return SourceService(db)


def get_category_service(db: Session = Depends(get_db)) -> CategoryService:
    """Build a category service bound to the request session.

    :param db: Request-scoped session.
    :returns: Category service.
    :rtype: CategoryService
    """
    return CategoryService(db)


def get_alert_service(db: Session = Depends(get_db)) -> AlertService:
    """Build an alert service bound to the request session.

    :param db: Request-scoped session.
    :returns: Alert service.
    :rtype: AlertService
    """
    return AlertService(db)


def get_current_user_id(request: Request) -> str:
    """Resolve the acting user from the session, then the legacy header.

    The session always wins so a header cannot impersonate another account;
    the header only satisfies callers that run without the middleware, which
    the application no longer exposes.

    :param request: Incoming request.
    :returns: Account identifier; ``anonymous`` when nothing is signed in.
    :rtype: str
    """
    user = getattr(request.state, "user", None)
    if user is not None:
        return str(user.id)
    return request.headers.get("X-User-ID", "anonymous")


def get_pagination_params(limit: int = 20, offset: int = 0) -> PageParams:
    """Build pagination parameters from query values.

    :param limit: Maximum items per page.
    :param offset: Number of items to skip.
    :returns: Pagination parameters.
    :rtype: PageParams
    """
    return PageParams(limit=limit, offset=offset)
