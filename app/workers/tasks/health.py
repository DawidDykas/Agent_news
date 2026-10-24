from celery import shared_task

from app.logging import get_logger

logger = get_logger(__name__)


@shared_task(bind=True, name="app.workers.tasks.health.ping")
def ping(self):
    logger.info("Celery ping task executed")
    return {"status": "pong", "worker": self.request.hostname}
