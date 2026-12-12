"""Cache policy for the browser assets.

``StaticFiles`` serves files with ``ETag``/``Last-Modified`` but no
``Cache-Control``, so browsers are free to reuse them heuristically — which
kept stale ES modules alive after an image rebuild, making a fix look broken
until a hard reload. ``no-cache`` keeps the files cacheable but forces a
revalidation on every load.
"""

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

STATIC_PREFIX = "/static/"


class StaticCacheMiddleware(BaseHTTPMiddleware):
    """Mark static asset responses as revalidation-only."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Add the cache directive to every response under ``/static/``.

        :param request: Incoming request.
        :param call_next: Next ASGI handler in the stack.
        :returns: Downstream response with the cache header applied.
        :rtype: Response
        """
        response = await call_next(request)
        if request.url.path.startswith(STATIC_PREFIX):
            response.headers["Cache-Control"] = "no-cache"
        return response
