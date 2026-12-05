"""Worker health-check task."""

from app.logging import get_logger
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(bind=True, name="app.workers.tasks.health.ping")
def ping(self):
    """Return a pong payload to confirm the worker is alive.

    :returns: Worker status and hostname.
    :rtype: dict
    """
    logger.info("Celery ping task executed")
    return {"status": "pong", "worker": self.request.hostname}
