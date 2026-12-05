"""Celery application package for background processing."""

# Importing the Celery app here ensures that shared_task resolves to a properly
# configured Celery instance (broker/result backend from settings) whenever any
# app.workers.* module is imported — e.g. from API routes calling .delay().
from app.workers.celery_app import celery_app

__all__ = ["celery_app"]
