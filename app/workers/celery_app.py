"""Celery application, queue routing and Beat schedule."""

from celery import Celery
from celery.signals import worker_process_init, worker_process_shutdown

from app.config import get_settings
from app.db.session import engine
from app.logging import setup_logging

settings = get_settings()


def create_celery_app() -> Celery:
    """Build the Celery application with queues, routes and the Beat schedule.

    :returns: Configured Celery application.
    :rtype: Celery
    """
    celery = Celery(
        "agent_news",
        include=[
            "app.workers.tasks.health",
            "app.workers.tasks.fetch",
            "app.workers.tasks.ai",
        ],
    )

    celery.conf.update(
        broker_url=str(settings.celery_broker_url),
        result_backend=str(settings.celery_result_backend),
        task_serializer=settings.celery.task_serializer,
        result_serializer=settings.celery.result_serializer,
        accept_content=settings.celery.accept_content,
        timezone=settings.celery.timezone,
        enable_utc=settings.celery.enable_utc,
        task_track_started=settings.celery.task_track_started,
        task_time_limit=settings.celery.task_time_limit,
        task_soft_time_limit=settings.celery.task_soft_time_limit,
        worker_prefetch_multiplier=settings.celery.worker_prefetch_multiplier,
        worker_max_tasks_per_child=settings.celery.worker_max_tasks_per_child,
        task_routes={
            "app.workers.tasks.health.ping": {"queue": "default"},
            "app.workers.tasks.fetch.*": {"queue": "fetch"},
            "app.workers.tasks.ai.send_due_reports": {"queue": "reports"},
            "app.workers.tasks.ai.send_report_email": {"queue": "reports"},
            "app.workers.tasks.ai.*": {"queue": "ai"},
        },
        beat_schedule={
            "health-ping-every-minute": {
                "task": "app.workers.tasks.health.ping",
                "schedule": 60.0,
            },
            "fetch-due-sources-every-5-minutes": {
                "task": "app.workers.tasks.fetch.fetch_due_sources",
                "schedule": 300.0,
            },
            "process-unprocessed-articles-every-10-minutes": {
                "task": "app.workers.tasks.ai.process_unprocessed",
                "schedule": 60.0,
            },
            "category-summaries-every-day": {
                "task": "app.workers.tasks.ai.generate_category_summaries",
                "schedule": 86400.0,
            },
            "send-due-reports-every-minute": {
                "task": "app.workers.tasks.ai.send_due_reports",
                "schedule": 60.0,
            },
            "generate-scheduled-summaries-every-minute": {
                "task": "app.workers.tasks.ai.generate_scheduled_summaries",
                "schedule": 60.0,
            },
        },
        task_default_queue="default",
        task_create_missing_queues=True,
    )

    celery.autodiscover_tasks(["app.workers"], related_name="tasks")

    return celery


celery_app = create_celery_app()


@worker_process_init.connect
def init_worker(**kwargs) -> None:
    """Configure logging when a worker process starts.

    :param kwargs: Celery signal keyword arguments.
    """
    setup_logging()


@worker_process_shutdown.connect
def shutdown_worker(**kwargs) -> None:
    """Dispose the database engine when a worker process stops.

    :param kwargs: Celery signal keyword arguments.
    """
    engine.dispose()


@celery_app.task(bind=True, ignore_result=True)
def debug_task(self) -> None:
    """No-op diagnostic task.

    :returns: ``None``.
    :rtype: None
    """
    pass
