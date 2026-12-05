"""Application exceptions mapped to HTTP responses by the API layer."""

from typing import Any


class AppException(Exception):
    """Base application exception carrying a code, HTTP status and details.

    :param message: Human-readable error message.
    :param code: Stable machine-readable error code.
    :param status_code: HTTP status returned to the client.
    :param details: Optional structured context.
    """

    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_ERROR",
        status_code: int = 500,
        details: dict[str, Any] | None = None,
    ) -> None:
        """Initialize the exception."""
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}
        super().__init__(message)


class NotFoundError(AppException):
    """Raised when a requested resource does not exist.

    :param resource: Resource type name.
    :param identifier: Identifier that was not found.
    """

    def __init__(self, resource: str, identifier: str | int) -> None:
        """Initialize the not-found error."""
        super().__init__(
            message=f"{resource} not found",
            code="NOT_FOUND",
            status_code=404,
            details={"resource": resource, "identifier": str(identifier)},
        )


class ValidationError(AppException):
    """Raised when input fails application-level validation.

    :param message: Human-readable validation message.
    :param details: Optional structured context.
    """

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        """Initialize the validation error."""
        super().__init__(
            message=message,
            code="VALIDATION_ERROR",
            status_code=422,
            details=details or {},
        )


class ConflictError(AppException):
    """Raised when an operation conflicts with existing data.

    :param message: Human-readable conflict message.
    :param details: Optional structured context.
    """

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        """Initialize the conflict error."""
        super().__init__(
            message=message,
            code="CONFLICT",
            status_code=409,
            details=details or {},
        )


class SourceFetchError(AppException):
    """Raised when a source cannot be fetched.

    :param source_id: Identifier of the failing source.
    :param message: Underlying fetch error message.
    """

    def __init__(self, source_id: str, message: str) -> None:
        """Initialize the source fetch error."""
        super().__init__(
            message=f"Failed to fetch source: {message}",
            code="SOURCE_FETCH_ERROR",
            status_code=502,
            details={"source_id": source_id},
        )


class ConfigurationError(AppException):
    """Raised when the application is misconfigured.

    :param message: Human-readable configuration message.
    """

    def __init__(self, message: str) -> None:
        """Initialize the configuration error."""
        super().__init__(
            message=message,
            code="CONFIGURATION_ERROR",
            status_code=500,
        )
