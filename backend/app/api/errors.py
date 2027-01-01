"""Uniform API error envelope, exception handlers, and request-id middleware.

Every error response has exactly the shape::

    {"code": "RESOURCE_NOT_FOUND", "message": "...", "request_id": "req_..."}

The request id is also returned as the ``X-Request-ID`` response header.
"""

from __future__ import annotations

import logging
import re
import uuid
from contextvars import ContextVar
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from ..core.exceptions import AppError
from ..observability.logging import bind_context, unbind_context

logger = logging.getLogger("app.errors")

#: Request id for the current task/request; structured logging binds this.
request_id_ctx: ContextVar[str | None] = ContextVar("request_id", default=None)

_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{8,128}$")
_REQUEST_ID_HEADER = "x-request-id"

_STATUS_CODE_TO_CODE: dict[int, str] = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "RESOURCE_NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
    500: "INTERNAL_ERROR",
    502: "BAD_GATEWAY",
    503: "SERVICE_UNAVAILABLE",
}

_GENERIC_MESSAGES: dict[int, str] = {
    401: "Authentication is required.",
    403: "You do not have permission to perform this action.",
    404: "The requested resource was not found.",
    409: "The request conflicts with the current state of the resource.",
    429: "Too many requests. Please slow down and try again.",
    500: "An unexpected error occurred. Please try again later.",
    503: "A required service is temporarily unavailable.",
}


def new_request_id() -> str:
    """Generate a new request id."""
    return f"req_{uuid.uuid4().hex}"


def resolve_request_id(incoming: str | None) -> str:
    """Reuse a well-formed inbound id, otherwise generate one."""
    if incoming and _REQUEST_ID_RE.match(incoming.strip()):
        return incoming.strip()
    return new_request_id()


def error_body(code: str, message: str, request_id: str) -> dict[str, str]:
    return {"code": code, "message": message, "request_id": request_id}


def current_request_id(request: Request | None = None) -> str:
    if request is not None:
        rid = request.scope.get("request_id")
        if isinstance(rid, str) and rid:
            return rid
    ctx = request_id_ctx.get()
    if ctx:
        return ctx
    return new_request_id()


class RequestIDMiddleware:
    """Pure-ASGI middleware: assign/propagate a request id and response header."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        incoming = None
        for key, value in scope.get("headers", []):
            if key == _REQUEST_ID_HEADER.encode():
                incoming = value.decode("latin-1", errors="replace")
                break

        request_id = resolve_request_id(incoming)
        scope["request_id"] = request_id
        token = request_id_ctx.set(request_id)
        bind_context(request_id=request_id)

        async def send_with_header(message: dict[str, Any]) -> None:
            if message.get("type") == "http.response.start":
                headers = message.setdefault("headers", [])
                already_set = any(
                    name.lower() == _REQUEST_ID_HEADER.encode() for name, _ in headers
                )
                if not already_set:
                    headers.append((b"x-request-id", request_id.encode("latin-1")))
            await send(message)

        try:
            await self.app(scope, receive, send_with_header)
        finally:
            unbind_context("request_id")
            request_id_ctx.reset(token)


def _safe_http_message(status_code: int, detail: Any) -> str:
    # Only echo string details that our own code intentionally raised.
    if isinstance(detail, str) and detail.strip() and detail != "Not Found":
        return detail
    return _GENERIC_MESSAGES.get(status_code, "The request could not be completed.")


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    request_id = current_request_id(request)
    code = _STATUS_CODE_TO_CODE.get(exc.status_code, "HTTP_ERROR")
    message = _safe_http_message(exc.status_code, exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content=error_body(code, message, request_id),
        headers={"X-Request-ID": request_id},
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    request_id = current_request_id(request)
    # Deliberately do NOT echo submitted values: they may contain passwords or
    # secrets. The envelope stays exactly {code,message,request_id}.
    error_count = len(exc.errors())
    if error_count:
        message = f"Request validation failed: {error_count} field error(s)."
    else:
        message = "Request validation failed."
    return JSONResponse(
        status_code=422,
        content=error_body("VALIDATION_ERROR", message, request_id),
        headers={"X-Request-ID": request_id},
    )


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    """Translate a typed domain error into the uniform envelope."""
    request_id = current_request_id(request)
    return JSONResponse(
        status_code=exc.status_code,
        content=error_body(exc.code, exc.message, request_id),
        headers={"X-Request-ID": request_id},
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = current_request_id(request)
    # Full traceback goes to server logs only — never to the client.
    logger.exception(
        "unhandled_exception request_id=%s method=%s path=%s",
        request_id,
        request.method,
        request.url.path,
    )
    return JSONResponse(
        status_code=500,
        content=error_body("INTERNAL_ERROR", _GENERIC_MESSAGES[500], request_id),
        headers={"X-Request-ID": request_id},
    )


def register_error_handling(app: FastAPI) -> None:
    """Install middleware and exception handlers on the application."""
    app.add_middleware(RequestIDMiddleware)
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
