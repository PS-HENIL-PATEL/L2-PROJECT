# =============================================================================
# MCP NEXUS — Tool Service
# =============================================================================
#
# PURPOSE:
# --------
# Business logic layer for interacting with MCP tools across all connected
# servers. Bridges the gap between API requests and the ClientManager.
# =============================================================================

from typing import Any, Dict, List

from app.mcp_client.client_manager import ClientManager


class ToolService:
    def __init__(self, client_manager: ClientManager):
        self.client_manager = client_manager

    async def list_tools(self) -> List[Dict[str, Any]]:
        """
        Get all tools from all connected MCP servers.
        
        The ClientManager already aggregates this and injects the 'server'
        key into each tool definition, making it easy for the UI to display.
        """
        return await self.client_manager.get_all_tools()

    async def execute_tool(self, server_name: str, tool_name: str, arguments: dict) -> Dict[str, Any]:
        """
        Execute a specific tool on a specific server.
        """
        result = await self.client_manager.call_tool(
            server_name=server_name,
            tool_name=tool_name,
            arguments=arguments
        )
        
        # Convert the MCP CallToolResult into a serializable dict for the API
        content = []
        for c in result.content:
            # Check the type of content block (TextContent, ImageContent, etc.)
            if c.type == "text":
                content.append({"type": "text", "text": getattr(c, "text", "")})
            elif c.type == "image":
                content.append({
                    "type": "image", 
                    "data": getattr(c, "data", ""),
                    "mimeType": getattr(c, "mimeType", "")
                })
                
        return {
            "isError": result.isError,
            "content": content
        }
