"""Shared schema primitives."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class ErrorResponse(BaseModel):
    """The single uniform error envelope."""

    code: str
    message: str
    request_id: str


class PageMeta(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int


class PaginatedResponse[T](BaseModel):
    """Generic paginated envelope: ``{items, meta}``."""

    items: list[T]
    meta: PageMeta

    model_config = ConfigDict(arbitrary_types_allowed=True)
