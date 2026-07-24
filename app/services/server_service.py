# =============================================================================
# MCP NEXUS — Server Service
# =============================================================================
#
# PURPOSE:
# --------
# Business logic layer for managing MCP server connections.
#
# DESIGN PATTERN: SERVICE LAYER
# -----------------------------
# The API route (servers.py) handles HTTP requests.
# The ClientManager handles low-level MCP protocol details.
# The Service Layer sits in between, handling business logic like
# aggregating status, mapping configuration to connections, etc.
# =============================================================================

from typing import Dict, Any, List

from app.core.config import Settings
from app.mcp_client.client_manager import ClientManager


class ServerService:
    def __init__(self, client_manager: ClientManager, settings: Settings):
        self.client_manager = client_manager
        self.settings = settings
        
        self.default_servers = [
            {"name": "Finance & Stock Market Intelligence", "url": f"http://127.0.0.1:{settings.finance_server_port}"},
            {"name": "Weather & Geo", "url": f"http://127.0.0.1:{settings.weather_server_port}"},
            {"name": "Database Analytics", "url": f"http://127.0.0.1:{settings.database_server_port}"},
            {"name": "GitHub Integration", "url": f"http://127.0.0.1:{settings.github_server_port}"},
            {"name": "Web Search & Intelligence", "url": f"http://127.0.0.1:{settings.web_search_server_port}"},
        ]

    async def connect_all_default_servers(self) -> None:
        """
        Connect to all default MCP servers concurrently with fast retry polling.
        Avoids blocking app startup and handles server startup race conditions instantly.
        """
        import asyncio
        import logging

        logger = logging.getLogger(__name__)

        async def _connect_single(server):
            MAX_RETRIES = 12
            POLL_INTERVAL = 0.5  # Check every 500ms

            for attempt in range(1, MAX_RETRIES + 1):
                success = await self.client_manager.connect_to_server(server["name"], server["url"])
                if success:
                    logger.info("Successfully connected to MCP server '%s' on attempt %d", server["name"], attempt)
                    return True
                await asyncio.sleep(POLL_INTERVAL)

            logger.warning("Could not connect to MCP server '%s' after %d attempts", server["name"], MAX_RETRIES)
            return False

        # Run connections to all default servers in parallel
        await asyncio.gather(*(_connect_single(srv) for srv in self.default_servers))

    def get_server_status(self) -> List[Dict[str, Any]]:
        """Get the connection status of all configured servers."""
        status_list = []
        connected_names = set(self.client_manager.servers.keys())
        
        for srv in self.default_servers:
            status_list.append({
                "name": srv["name"],
                "url": srv["url"],
                "status": "connected" if srv["name"] in connected_names else "disconnected"
            })
            
        return status_list
