# =============================================================================
# MCP NEXUS — Tools API Router
# =============================================================================

from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.dependencies import get_tool_service
from app.services.tool_service import ToolService

router = APIRouter(prefix="/tools", tags=["Tools"])


class ExecuteToolRequest(BaseModel):
    server: str
    name: str
    arguments: dict


@router.get("")
async def list_tools(
    tool_service: ToolService = Depends(get_tool_service)
) -> Any:
    """List all available tools from all connected MCP servers."""
    return await tool_service.list_tools()


@router.post("/execute")
async def execute_tool(
    request: ExecuteToolRequest,
    tool_service: ToolService = Depends(get_tool_service)
) -> Any:
    """Execute a specific tool on a specific server."""
    return await tool_service.execute_tool(
        server_name=request.server,
        tool_name=request.name,
        arguments=request.arguments
    )
