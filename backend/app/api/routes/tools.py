"""Tool catalog endpoints (read-only for users)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from ...models.user import User
from ...schemas.tool import ToolPublicMetadata
from ...services.tool_service import ToolService
from ..deps import get_current_user

router = APIRouter(prefix="/tools", tags=["tools"])


@router.get("", response_model=list[ToolPublicMetadata])
async def list_tools(
    current_user: User = Depends(get_current_user),
) -> list[ToolPublicMetadata]:
    return ToolService().list_tools()


@router.get("/{tool_name}", response_model=ToolPublicMetadata)
async def get_tool(
    tool_name: str,
    current_user: User = Depends(get_current_user),
) -> ToolPublicMetadata:
    return ToolService().get_tool(tool_name)
