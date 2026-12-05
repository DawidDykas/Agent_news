"""Router aggregation for the versioned API."""

from fastapi import APIRouter

from app.api.v1.routes import ai, alerts, categories, feed, health, preferences, sources, tasks
from app.api import ui_routes

router = APIRouter()

router.include_router(health.router)
router.include_router(sources.router)
router.include_router(categories.router)
router.include_router(alerts.router)
router.include_router(tasks.router)
router.include_router(ai.router)
router.include_router(preferences.router)
router.include_router(feed.router)
router.include_router(ui_routes.router)
