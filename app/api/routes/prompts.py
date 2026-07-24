# =============================================================================
# MCP NEXUS — Prompts API Router
# =============================================================================

from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.dependencies import get_prompt_service
from app.services.prompt_service import PromptService

router = APIRouter(prefix="/prompts", tags=["Prompts"])


class RenderPromptRequest(BaseModel):
    server: str
    name: str
    arguments: dict


@router.get("")
async def list_prompts(
    prompt_service: PromptService = Depends(get_prompt_service)
) -> Any:
    """List all available prompts from all connected MCP servers."""
    return await prompt_service.list_prompts()


@router.post("/render")
async def render_prompt(
    request: RenderPromptRequest,
    prompt_service: PromptService = Depends(get_prompt_service)
) -> Any:
    """Render a specific prompt on a specific server."""
    return await prompt_service.render_prompt(
        server_name=request.server,
        prompt_name=request.name,
        arguments=request.arguments
    )
