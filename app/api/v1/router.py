from fastapi import APIRouter

from app.api.v1.routes import ai, alerts, categories, health, sources, tasks

router = APIRouter()

router.include_router(health.router)
router.include_router(sources.router)
router.include_router(categories.router)
router.include_router(alerts.router)
router.include_router(tasks.router)
router.include_router(ai.router)
