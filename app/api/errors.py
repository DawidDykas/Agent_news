"""JSON exception handlers for the FastAPI application."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.exceptions import AppException, ConfigurationError, NotFoundError, ValidationError
from app.logging import get_logger

logger = get_logger(__name__)


def register_exception_handlers(app: FastAPI) -> None:
    """Register handlers for application and unhandled exceptions.

    :param app: FastAPI application.
    """
    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException):
        """Serialize an application exception as a JSON error response.

        :param request: Incoming request.
        :param exc: Application exception.
        :returns: JSON error response.
        :rtype: JSONResponse
        """
        logger.warning(
            "Application exception",
            code=exc.code,
            message=exc.message,
            details=exc.details,
            path=request.url.path,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                },
            },
        )

    @app.exception_handler(NotFoundError)
    async def not_found_handler(request: Request, exc: NotFoundError):
        """Serialize a not-found error.

        :param request: Incoming request.
        :param exc: Not-found exception.
        :returns: JSON error response.
        :rtype: JSONResponse
        """
        return await app_exception_handler(request, exc)

    @app.exception_handler(ValidationError)
    async def validation_error_handler(request: Request, exc: ValidationError):
        """Serialize an application validation error.

        :param request: Incoming request.
        :param exc: Validation exception.
        :returns: JSON error response.
        :rtype: JSONResponse
        """
        return await app_exception_handler(request, exc)

    @app.exception_handler(ConfigurationError)
    async def config_error_handler(request: Request, exc: ConfigurationError):
        """Log and serialize a configuration error.

        :param request: Incoming request.
        :param exc: Configuration exception.
        :returns: JSON error response.
        :rtype: JSONResponse
        """
        logger.error("Configuration error", message=exc.message, path=request.url.path)
        return await app_exception_handler(request, exc)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        """Log unexpected failures and return a generic 500 response.

        :param request: Incoming request.
        :param exc: Unexpected exception.
        :returns: JSON error response.
        :rtype: JSONResponse
        """
        logger.error("Unhandled exception", path=request.url.path, error=str(exc))
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected error occurred",
                    "details": {},
                },
            },
        )
