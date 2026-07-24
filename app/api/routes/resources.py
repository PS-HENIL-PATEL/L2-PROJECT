# =============================================================================
# MCP NEXUS — Resources API Router
# =============================================================================

from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.dependencies import get_resource_service
from app.services.resource_service import ResourceService

router = APIRouter(prefix="/resources", tags=["Resources"])


class ReadResourceRequest(BaseModel):
    server: str
    uri: str


@router.get("")
async def list_resources(
    resource_service: ResourceService = Depends(get_resource_service)
) -> Any:
    """List all available resources from all connected MCP servers."""
    return await resource_service.list_resources()


@router.post("/read")
async def read_resource(
    request: ReadResourceRequest,
    resource_service: ResourceService = Depends(get_resource_service)
) -> Any:
    """Read a specific resource from a specific server."""
    return await resource_service.read_resource(
        server_name=request.server,
        uri=request.uri
    )
