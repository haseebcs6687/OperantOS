from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.agents.tool_registry import execute_tool, list_tools_for_actor
from app.api.deps import get_current_actor
from app.core.database import get_db
from app.core.security import Actor
from app.schemas.tool import (
    ToolExecuteRequest,
    ToolExecuteResponse,
    ToolListResponse,
)

router = APIRouter(prefix="/tools", tags=["tools"])


@router.get("", response_model=ToolListResponse)
def list_tools(
    only_authorized: bool = Query(default=False),
    actor: Actor = Depends(get_current_actor),
) -> ToolListResponse:
    """Return machine-readable tool schemas (OpenAI/MCP-friendly) for dynamic discovery."""
    return ToolListResponse(
        tools=list_tools_for_actor(actor, only_authorized=only_authorized)
    )


@router.post("/{tool_name}/execute", response_model=ToolExecuteResponse)
def run_tool(
    tool_name: str,
    payload: ToolExecuteRequest,
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
) -> ToolExecuteResponse:
    """Validate arguments, enforce tool scope, execute against DB state, and log execution."""
    return execute_tool(db, actor, tool_name, payload.arguments)
