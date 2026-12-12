"""FastAPI application factory and route registration for Agent News."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles

from app.api import ui_routes
from app.api.errors import register_exception_handlers
from app.api.v1.routes import (
    ai,
    alerts,
    articles,
    categories,
    dashboard,
    feed,
    health,
    preferences,
    sources,
    tasks,
)
from app.auth.middleware import AuthMiddleware
from app.auth.session import ensure_usable_secret_key
from app.config import get_settings
from app.logging import setup_logging
from app.ui.csrf import CSRFMiddleware
from app.ui.static_cache import StaticCacheMiddleware

logger = logging.getLogger(__name__)


def add_routes_with_prefix(app: FastAPI, router, prefix: str) -> None:
    """Manually add routes from a router with a prefix.

    :param app: Target FastAPI application.
    :param router: Router whose routes are copied.
    :param prefix: Path prefix prepended to every route.
    """
    for route in router.routes:
        if hasattr(route, "path"):
            new_route = APIRoute(
                path=f"{prefix}{route.path}",
                endpoint=route.endpoint,
                methods=route.methods,
                response_model=route.response_model,
                name=route.name,
                tags=route.tags,
                dependencies=route.dependencies,
                summary=route.summary,
                description=route.description,
                response_description=route.response_description,
                response_class=route.response_class,
                status_code=route.status_code,
                operation_id=route.operation_id,
                deprecated=route.deprecated,
            )
            app.router.routes.append(new_route)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Configure logging and warn about insecure defaults at startup.

    :param app: FastAPI application instance.
    """
    setup_logging()
    settings = get_settings()
    ensure_usable_secret_key(
        settings.security.secret_key.get_secret_value(),
        debug=settings.debug,
    )
    if settings.security.uses_default_secret:
        logger.warning(
            "SECURITY__SECRET_KEY is a shipped placeholder; every session "
            "cookie it signs can be forged. Debug mode tolerates it, a "
            "deployment refuses to start until the key is replaced.",
        )
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    :returns: Configured application instance.
    :rtype: FastAPI
    """
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        description="News aggregation and AI summarization system",
        version="0.3.0",
        debug=settings.debug,
        lifespan=lifespan,
    )

    app.mount(
        "/static",
        StaticFiles(directory=Path(__file__).parent / "static"),
        name="static",
    )
    app.add_middleware(StaticCacheMiddleware)
    app.add_middleware(AuthMiddleware)
    app.add_middleware(CSRFMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    # API routes with /api/v1 prefix
    add_routes_with_prefix(app, health.router, "/api/v1")
    add_routes_with_prefix(app, sources.router, "/api/v1")
    add_routes_with_prefix(app, categories.router, "/api/v1")
    add_routes_with_prefix(app, alerts.router, "/api/v1")
    add_routes_with_prefix(app, feed.router, "/api/v1")
    add_routes_with_prefix(app, articles.router, "/api/v1")
    add_routes_with_prefix(app, preferences.router, "/api/v1")
    add_routes_with_prefix(app, tasks.router, "/api/v1")
    add_routes_with_prefix(app, ai.router, "/api/v1")
    add_routes_with_prefix(app, dashboard.router, "/api/v1")

    # UI routes at root level (for HTML pages)
    add_routes_with_prefix(app, ui_routes.router, "")

    @app.get("/")
    async def root():
        """Return basic service metadata.

        :returns: Service name, version and documentation links.
        :rtype: dict[str, str]
        """
        return {
            "name": settings.app_name,
            "version": "0.3.0",
            "docs": "/docs",
            "health": "/api/v1/health/live",
        }

    return app


app = create_app()
