"""Agent CRUD endpoints (all owned by the authenticated user)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.constants import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from ...models.user import User
from ...schemas.agent import AgentCreate, AgentOut, AgentUpdate
from ...schemas.common import PaginatedResponse
from ...services.agent_service import AgentService
from ..deps import get_current_user, get_db

router = APIRouter(prefix="/agents", tags=["agents"])


@router.post("", response_model=AgentOut, status_code=201)
async def create_agent(
    payload: AgentCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AgentOut:
    return await AgentService(session).create(current_user.id, payload)


@router.get("", response_model=PaginatedResponse[AgentOut])
async def list_agents(
    page: int = Query(1, ge=1),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedResponse[AgentOut]:
    return await AgentService(session).list(current_user.id, page=page, page_size=page_size)


@router.get("/{agent_id}", response_model=AgentOut)
async def get_agent(
    agent_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AgentOut:
    return await AgentService(session).get(current_user.id, agent_id)


@router.patch("/{agent_id}", response_model=AgentOut)
async def update_agent(
    agent_id: uuid.UUID,
    payload: AgentUpdate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AgentOut:
    return await AgentService(session).update(current_user.id, agent_id, payload)


@router.delete("/{agent_id}", status_code=204)
async def delete_agent(
    agent_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    await AgentService(session).delete(current_user.id, agent_id)
    return Response(status_code=204)
