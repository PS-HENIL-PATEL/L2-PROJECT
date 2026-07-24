# =============================================================================
# MCP NEXUS — Servers API Router
# =============================================================================
#
# PURPOSE:
# --------
# REST API endpoints for managing MCP server connections.
# =============================================================================

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.dependencies import get_server_service
from app.services.server_service import ServerService

router = APIRouter(prefix="/servers", tags=["Servers"])


class ServerStatusResponse(BaseModel):
    name: str
    url: str
    status: str


class ConnectionRequest(BaseModel):
    name: str
    url: str


@router.get("", response_model=List[ServerStatusResponse])
async def list_servers(
    server_service: ServerService = Depends(get_server_service)
) -> Any:
    """List all configured MCP servers and their current connection status."""
    return server_service.get_server_status()


@router.post("/connect")
async def connect_server(
    request: ConnectionRequest,
    server_service: ServerService = Depends(get_server_service)
) -> Any:
    """Manually connect to an MCP server."""
    success = await server_service.client_manager.connect_to_server(request.name, request.url)
    if not success:
        raise HTTPException(status_code=500, detail=f"Failed to connect to {request.name}")
    return {"status": "success", "message": f"Connected to {request.name}"}


@router.post("/disconnect/{name}")
async def disconnect_server(
    name: str,
    server_service: ServerService = Depends(get_server_service)
) -> Any:
    """Manually disconnect from an MCP server."""
    await server_service.client_manager.disconnect(name)
    return {"status": "success", "message": f"Disconnected from {name}"}
