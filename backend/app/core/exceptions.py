"""Application-specific exceptions for safe API failures."""

from typing import Any


class ApplicationError(Exception):
    """Base exception for controlled application errors."""

    def __init__(
        self,
        *,
        code: str,
        message: str,
        status_code: int = 400,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)

        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details


class ResourceNotFoundError(ApplicationError):
    """Raised when a requested resource does not exist."""

    def __init__(
        self,
        *,
        code: str = "resource_not_found",
        message: str = "The requested resource was not found.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=404,
            details=details,
        )


class InvalidRequestError(ApplicationError):
    """Raised when supplied input cannot be accepted."""

    def __init__(
        self,
        *,
        code: str = "invalid_request",
        message: str = "The request is invalid.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=400,
            details=details,
        )