# =============================================================================
# MCP NEXUS — Resource Service
# =============================================================================
#
# PURPOSE:
# --------
# Business logic layer for interacting with MCP resources across all connected
# servers. Resources provide read-only context (like files, DB schemas, etc).
# =============================================================================

from typing import Any, Dict, List

from app.mcp_client.client_manager import ClientManager


class ResourceService:
    def __init__(self, client_manager: ClientManager):
        self.client_manager = client_manager

    async def list_resources(self) -> List[Dict[str, Any]]:
        """
        Get all resources from all connected MCP servers.
        """
        return await self.client_manager.get_all_resources()

    async def read_resource(self, server_name: str, uri: str) -> Dict[str, Any]:
        """
        Read the contents of a specific resource from a server.
        """
        result = await self.client_manager.read_resource(
            server_name=server_name,
            uri=uri
        )
        
        # Convert the MCP ReadResourceResult into a serializable dict
        contents = []
        for c in result.contents:
            if c.type == "text":
                contents.append({
                    "type": "text",
                    "uri": str(c.uri),
                    "mimeType": c.mimeType,
                    "text": getattr(c, "text", "")
                })
            elif c.type == "blob":
                contents.append({
                    "type": "blob",
                    "uri": str(c.uri),
                    "mimeType": c.mimeType,
                    "blob": getattr(c, "blob", "")
                })
                
        return {
            "contents": contents
        }
