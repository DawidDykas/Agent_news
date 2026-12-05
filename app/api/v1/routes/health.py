"""Liveness and readiness endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_settings_dependency
from app.config import Settings
from app.schemas.common import BaseSchema

router = APIRouter(prefix="/health", tags=["health"])


class HealthResponse(BaseSchema):
    """Liveness response payload."""

    status: str
    app: str
    version: str
    environment: str


class ReadinessResponse(BaseSchema):
    """Readiness response with dependency checks."""

    status: str
    checks: dict[str, bool]


@router.get("/live", response_model=HealthResponse)
async def liveness_check(settings: Settings = Depends(get_settings_dependency)):
    """Report that the process is running.

    :param settings: Application settings dependency.
    :returns: Liveness payload.
    :rtype: HealthResponse
    """
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        version=settings.version if hasattr(settings, "version") else "0.3.0",
        environment=settings.environment,
    )


@router.get("/ready", response_model=ReadinessResponse)
async def readiness_check(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings_dependency),
):
    """Check database and Redis connectivity.

    :param db: Request-scoped session.
    :param settings: Application settings dependency.
    :returns: Readiness payload with per-dependency checks.
    :rtype: ReadinessResponse
    """
    checks = {}

    # Database check
    try:
        db.execute(text("SELECT 1"))
        checks["database"] = True
    except Exception:
        checks["database"] = False

    # Redis check
    try:
        import redis

        r = redis.from_url(str(settings.redis_url))
        r.ping()
        checks["redis"] = True
    except Exception:
        checks["redis"] = False

    all_healthy = all(checks.values())

    return ReadinessResponse(
        status="ok" if all_healthy else "degraded",
        checks=checks,
    )
