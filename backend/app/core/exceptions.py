"""Typed domain exceptions and stable API error codes.

The HTTP layer (``app/api/errors.py``) translates an :class:`AppError` into the
uniform ``{code, message, request_id}`` envelope. Raising a domain exception is
the preferred way for services/engine code to signal an expected failure.
"""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base class for all expected, safe-to-expose application errors."""

    #: Stable machine-readable code used in the API envelope.
    code: str = "APP_ERROR"
    #: Default HTTP status when this error reaches the API layer.
    status_code: int = 400

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: Any = None,
    ) -> None:
        if message is None:
            message = (
                self.__class__.__doc__.strip().splitlines()[0]
                if self.__doc__
                else "Application error."
            )
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        # Internal/structured detail; never serialized to clients by default.
        self.details = details


# --------------------------------------------------------------------------- #
# Auth / identity
# --------------------------------------------------------------------------- #
class AuthenticationError(AppError):
    """Authentication is required or the supplied credentials are invalid."""

    code = "UNAUTHORIZED"
    status_code = 401


class InvalidCredentialsError(AuthenticationError):
    """The email/password pair did not match."""

    code = "INVALID_CREDENTIALS"
    status_code = 401


class TokenError(AuthenticationError):
    """The bearer token is missing, malformed, expired, or has bad claims."""

    code = "INVALID_TOKEN"
    status_code = 401


class PermissionDeniedError(AppError):
    """The authenticated user may not perform this action."""

    code = "FORBIDDEN"
    status_code = 403


# --------------------------------------------------------------------------- #
# Resources / validation / conflicts
# --------------------------------------------------------------------------- #
class ResourceNotFoundError(AppError):
    """The resource does not exist or is not owned by the current user."""

    code = "RESOURCE_NOT_FOUND"
    status_code = 404


class ConflictError(AppError):
    """The request conflicts with the current resource state."""

    code = "CONFLICT"
    status_code = 409


class EmailAlreadyExistsError(ConflictError):
    """A user with the normalized email already exists."""

    code = "EMAIL_ALREADY_EXISTS"
    status_code = 409


class AgentDisabledError(ConflictError):
    """The target agent is disabled and cannot run."""

    code = "AGENT_DISABLED"
    status_code = 409


class InvalidStateTransitionError(ConflictError):
    """An execution status transition is not allowed by the state machine."""

    code = "INVALID_STATE_TRANSITION"
    status_code = 409


class DomainValidationError(AppError):
    """Business-rule validation failed (distinct from request-schema 422)."""

    code = "VALIDATION_ERROR"
    status_code = 422
