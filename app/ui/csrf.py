"""CSRF protection for cookie-authenticated UI routes."""

import secrets

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

COOKIE_NAME = "agent-news-csrf"
HEADER_NAME = "X-CSRF-Token"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
COOKIE_MAX_AGE = 60 * 60 * 24 * 7


def generate_token() -> str:
    """Return a new unpredictable CSRF token.

    :returns: URL-safe random token.
    :rtype: str
    """
    return secrets.token_urlsafe(32)


def request_token(request: Request) -> str:
    """Return the CSRF token attached to the request state.

    :param request: Incoming request.
    :returns: Token generated or read by the middleware.
    :rtype: str
    """
    return getattr(request.state, "csrf_token", "")


class CSRFMiddleware(BaseHTTPMiddleware):
    """Reject unsafe UI requests that do not echo the CSRF token.

    API routes under ``/api/v1`` are stateless and unauthenticated, so they are
    intentionally excluded from this check.
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Validate the token header and refresh the cookie when needed.

        :param request: Incoming request.
        :param call_next: Next ASGI handler in the stack.
        :returns: Downstream response, or a ``403`` JSON error.
        :rtype: Response
        """
        token = request.cookies.get(COOKIE_NAME) or generate_token()
        request.state.csrf_token = token

        if (
            request.method.upper() not in SAFE_METHODS
            and not request.url.path.startswith("/api/v1")
        ):
            submitted = request.headers.get(HEADER_NAME, "")
            if not submitted or not secrets.compare_digest(submitted, token):
                return JSONResponse({"detail": "CSRF token missing or invalid"}, status_code=403)

        response = await call_next(request)
        if request.cookies.get(COOKIE_NAME) != token:
            response.set_cookie(
                COOKIE_NAME,
                token,
                max_age=COOKIE_MAX_AGE,
                httponly=True,
                samesite="lax",
                secure=request.url.scheme == "https",
            )
        return response
