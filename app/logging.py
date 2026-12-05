"""Structured logging configuration built on structlog."""

import logging
import sys
from typing import Any

import structlog
from structlog.types import EventDict, Processor

from app.config import get_settings


def add_app_name(logger: Any, method_name: str, event_dict: EventDict) -> EventDict:
    """Add the application name and environment to a log event.

    :param logger: Wrapped logger instance.
    :param method_name: Logging method that was called.
    :param event_dict: Log event being processed.
    :returns: Updated event dictionary.
    :rtype: EventDict
    """
    settings = get_settings()
    event_dict["app"] = settings.app_name
    event_dict["environment"] = settings.environment
    return event_dict


def add_request_id(logger: Any, method_name: str, event_dict: EventDict) -> EventDict:
    """Add the current request identifier from context variables when present.

    :param logger: Wrapped logger instance.
    :param method_name: Logging method that was called.
    :param event_dict: Log event being processed.
    :returns: Updated event dictionary.
    :rtype: EventDict
    """
    import contextvars

    request_id: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="")
    rid = request_id.get()
    if rid:
        event_dict["request_id"] = rid
    return event_dict


def drop_color_message_key(logger: Any, method_name: str, event_dict: EventDict) -> EventDict:
    """Remove the ``color_message`` key from a log event.

    :param logger: Wrapped logger instance.
    :param method_name: Logging method that was called.
    :param event_dict: Log event being processed.
    :returns: Updated event dictionary.
    :rtype: EventDict
    """
    event_dict.pop("color_message", None)
    return event_dict


def setup_logging() -> None:
    """Configure structlog and the standard library logging system.

    Uses JSON rendering when ``log_format`` is ``json`` and a colored console
    renderer otherwise.
    """
    settings = get_settings()

    shared_processors: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.stdlib.ExtraAdder(),
        drop_color_message_key,
        add_app_name,
        add_request_id,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
    ]

    if settings.log_format == "json":
        shared_processors.append(structlog.processors.JSONRenderer())
    else:
        shared_processors.append(structlog.dev.ConsoleRenderer(colors=True))

    structlog.configure(
        processors=shared_processors,
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=log_level,
    )

    logging.getLogger("uvicorn.access").handlers = []
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("celery").setLevel(logging.INFO)


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a bound structlog logger for the given name.

    :param name: Logger name, typically ``__name__``.
    :returns: Bound structlog logger.
    :rtype: structlog.stdlib.BoundLogger
    """
    return structlog.get_logger(name)
