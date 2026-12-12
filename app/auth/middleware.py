"""Request-level authentication for every route outside ``/api/v1/health``."""

import logging
from dataclasses import dataclass
from uuid import UUID

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse, Response

from app.auth.session import get_codec
from app.db.models.user import User
from app.db.session import SessionLocal

logger = logging.getLogger(__name__)

PUBLIC_PATHS = frozenset({"/login", "/logout"})
PUBLIC_PREFIXES = (
    "/static/",
    "/api/v1/health",
    "/docs",
    "/redoc",
    "/openapi.json",
)
API_PREFIX = "/api/"


@dataclass(frozen=True)
class CurrentUser:
    """Session-backed identity attached to ``request.state.user``.

    :param id: Account identifier.
    :param username: Display name.
    :param is_admin: Whether the account may administer the app.
    """

    id: UUID
    username: str
    is_admin: bool


def is_public(path: str) -> bool:
    """Report whether a path bypasses authentication.

    :param path: Request path.
    :returns: ``True`` for the login form, static assets and the health probe.
    :rtype: bool
    """
    return path in PUBLIC_PATHS or path.startswith(PUBLIC_PREFIXES)


def load_user(user_id: str) -> CurrentUser | None:
    """Load an active account by identifier.

    :param user_id: Identifier decoded from the session cookie.
    :returns: The identity, or ``None`` when the row is missing or disabled.
    :rtype: CurrentUser | None
    """
    try:
        identifier = UUID(user_id)
    except (TypeError, ValueError):
        return None
    session = SessionLocal()
    try:
        user = session.get(User, identifier)
        if user is None or not user.is_active:
            return None
        return CurrentUser(id=user.id, username=user.username, is_admin=user.is_admin)
    finally:
        session.close()


class AuthMiddleware(BaseHTTPMiddleware):
    """Attach the signed-in user and refuse anonymous requests.

    API routes answer ``401`` so fetch() callers see the real status; pages
    redirect to the login form, and HTMX partials get ``HX-Redirect`` so no
    login page is swapped into a fragment.
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Resolve the session cookie and enforce access.

        :param request: Incoming request.
        :param call_next: Next ASGI handler in the stack.
        :returns: Downstream response, a redirect or a ``401``.
        :rtype: Response
        """
        path = request.url.path
        codec = get_codec()
        session = codec.loads(request.cookies.get(codec.cookie_name))
        user = load_user(session.user_id) if session else None
        request.state.user = user

        if user is None and not is_public(path):
            target = f"/login?next={path}"
            if request.headers.get("hx-request"):
                return Response(status_code=401, headers={"HX-Redirect": target})
            if path.startswith(API_PREFIX):
                return JSONResponse(
                    {"detail": "Not authenticated"},
                    status_code=401,
                    headers={"WWW-Authenticate": "Cookie"},
                )
            return RedirectResponse(target, status_code=303)

        return await call_next(request)
