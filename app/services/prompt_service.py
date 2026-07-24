# =============================================================================
# MCP NEXUS — Prompt Service
# =============================================================================
#
# PURPOSE:
# --------
# Business logic layer for interacting with MCP Prompts. Prompts are templates
# hosted by the server that can be rendered with arguments.
# =============================================================================

from typing import Any, Dict, List

from app.mcp_client.client_manager import ClientManager


class PromptService:
    def __init__(self, client_manager: ClientManager):
        self.client_manager = client_manager

    async def list_prompts(self) -> List[Dict[str, Any]]:
        """
        Get all prompts from all connected MCP servers.
        """
        return await self.client_manager.get_all_prompts()

    async def render_prompt(self, server_name: str, prompt_name: str, arguments: dict) -> Dict[str, Any]:
        """
        Ask the server to render a prompt template with the provided arguments.
        """
        result = await self.client_manager.get_prompt(
            server_name=server_name,
            prompt_name=prompt_name,
            arguments=arguments
        )
        
        # Convert the MCP GetPromptResult into a serializable dict
        messages = []
        for msg in result.messages:
            content_type = msg.content.type
            content = {}
            if content_type == "text":
                content = {"type": "text", "text": getattr(msg.content, "text", "")}
            elif content_type == "image":
                content = {
                    "type": "image", 
                    "data": getattr(msg.content, "data", ""),
                    "mimeType": getattr(msg.content, "mimeType", "")
                }
            elif content_type == "resource":
                res = getattr(msg.content, "resource", None)
                res_dict = {}
                if res:
                    if res.type == "text":
                        res_dict = {"type": "text", "uri": str(res.uri), "text": getattr(res, "text", ""), "mimeType": getattr(res, "mimeType", "")}
                    elif res.type == "blob":
                        res_dict = {"type": "blob", "uri": str(res.uri), "blob": getattr(res, "blob", ""), "mimeType": getattr(res, "mimeType", "")}
                content = {"type": "resource", "resource": res_dict}

            messages.append({
                "role": msg.role,
                "content": content
            })
            
        return {
            "description": result.description,
            "messages": messages
        }
