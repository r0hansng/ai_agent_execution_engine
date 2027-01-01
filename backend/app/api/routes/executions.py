"""Execution endpoints: create/run, list, detail, steps, delete."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.constants import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from ...engine.lifecycle import ExecutionStatus
from ...llm.base import BaseLLMProvider
from ...models.user import User
from ...schemas.common import PaginatedResponse
from ...schemas.execution import ExecutionCreate, ExecutionOut, ExecutionStepOut
from ...services.execution_service import ExecutionService
from ..deps import async_session_factory, get_current_user, get_db, get_llm_provider

router = APIRouter(prefix="/executions", tags=["executions"])


@router.post("", response_model=ExecutionOut)
async def create_execution(
    payload: ExecutionCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key", max_length=128),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    provider: BaseLLMProvider = Depends(get_llm_provider),
) -> ExecutionOut:
    key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None
    service = ExecutionService(session, provider, async_session_factory)
    return await service.create_and_run(current_user.id, payload, key)


@router.get("", response_model=PaginatedResponse[ExecutionOut])
async def list_executions(
    page: int = Query(1, ge=1),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    status: ExecutionStatus | None = Query(default=None),
    agent_id: uuid.UUID | None = Query(default=None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedResponse[ExecutionOut]:
    service = ExecutionService(session, None, async_session_factory)
    return await service.list(
        current_user.id,
        page=page,
        page_size=page_size,
        status=status.value if status else None,
        agent_id=agent_id,
    )


@router.get("/{execution_id}", response_model=ExecutionOut)
async def get_execution(
    execution_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExecutionOut:
    service = ExecutionService(session, None, async_session_factory)
    return await service.get_detail(current_user.id, execution_id)


@router.get("/{execution_id}/steps", response_model=list[ExecutionStepOut])
async def list_execution_steps(
    execution_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ExecutionStepOut]:
    service = ExecutionService(session, None, async_session_factory)
    return await service.list_steps(current_user.id, execution_id)


@router.delete("/{execution_id}", status_code=204)
async def delete_execution(
    execution_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    service = ExecutionService(session, None, async_session_factory)
    await service.delete(current_user.id, execution_id)
    return Response(status_code=204)
