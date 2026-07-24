# =============================================================================
# MCP NEXUS — Client Manager
# =============================================================================
#
# PURPOSE:
# --------
# Manages active connections to multiple MCP servers, aggregates their tools,
# resources, and prompts, and routes requests to the correct server.
#
# DESIGN PATTERN: FACADE
# ----------------------
# This class acts as a Facade. The rest of our FastAPI app doesn't need to
# know about streams, ClientSessions, or JSON-RPC routing. It just asks the
# ClientManager: "Execute this tool" and the manager handles the complexity.
#
# HOW IT WORKS:
# -------------
# 1. We connect to a server via SSE (using TransportFactory)
# 2. We initialize an MCP `ClientSession` over that transport
# 3. We call `session.initialize()` to perform the protocol handshake
# 4. We store the active session in a dictionary
# 5. When the UI asks for tools, we iterate through all sessions and aggregate
#
# THIS IS THE HARDEST PART OF MCP.
# Managing long-lived async tasks in a web framework requires care.
# We use `asyncio.Task` to keep the sessions alive in the background.
# =============================================================================

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, AsyncGenerator, Dict, List, Optional

from mcp import ClientSession
from mcp.types import Tool, Prompt, Resource, CallToolResult, GetPromptResult, ReadResourceResult

from app.core.event_bus import EventBus
from app.mcp_client.transport_factory import TransportFactory

logger = logging.getLogger(__name__)


@dataclass
class ConnectedServer:
    """Holds state for an active server connection."""
    name: str
    url: str
    session: ClientSession
    _transport_task: asyncio.Task  # The background task keeping the connection open


class ClientManager:
    """
    Manages connections to multiple MCP servers.
    
    This is instantiated once (as a singleton) during app startup.
    """

    def __init__(self, event_bus: EventBus):
        self.event_bus = event_bus
        # Dictionary mapping server_name -> ConnectedServer
        self.servers: Dict[str, ConnectedServer] = {}
        logger.info("ClientManager initialized")

    async def connect_to_server(self, name: str, url: str) -> bool:
        """
        Connect to an MCP server and initialize the session.
        
        This is tricky because the transport context manager (`async with`)
        needs to stay open *while* the session is active. We solve this by
        running the connection in a background asyncio Task.
        """
        if name in self.servers:
            logger.warning("Server '%s' is already connected", name)
            return True

        logger.info("Initiating connection to server '%s' at %s", name, url)

        # We create a Future to signal when the connection is fully initialized
        init_complete = asyncio.Future()

        async def _run_connection():
            try:
                # 1. Create the transport
                async with TransportFactory.create_sse_transport(url) as (read, write):
                    
                    # 2. Create the session over the transport
                    async with ClientSession(read, write) as session:
                        
                        # 3. Perform the MCP handshake
                        await session.initialize()
                        logger.info("Server '%s' initialized successfully", name)
                        
                        # Signal the main thread that initialization succeeded
                        init_complete.set_result(session)
                        
                        # Wait here forever (until cancelled) to keep the context managers open
                        # If this exits, the `async with` blocks close the connection.
                        await asyncio.Event().wait()
                        
            except Exception as e:
                logger.error("Connection task for '%s' failed: %s", name, e)
                if not init_complete.done():
                    init_complete.set_exception(e)
                # Cleanup if we fail mid-flight
                self.servers.pop(name, None)

        # Start the background task
        task = asyncio.create_task(_run_connection())

        try:
            # Wait for initialization to complete
            session = await init_complete
            
            # Store the active connection
            self.servers[name] = ConnectedServer(
                name=name,
                url=url,
                session=session,
                _transport_task=task
            )
            
            # Publish an event to the EventBus (Observer pattern!)
            await self.event_bus.emit(
                "client.connected", 
                {"server": name, "url": url}
            )
            return True
            
        except Exception as e:
            logger.error("Failed to connect to '%s': %s", name, e)
            task.cancel()
            return False

    async def disconnect(self, name: str) -> None:
        """Disconnect from a specific server."""
        if name in self.servers:
            server = self.servers.pop(name)
            server._transport_task.cancel()
            logger.info("Disconnected from server '%s'", name)
            await self.event_bus.emit("client.disconnected", {"server": name})

    async def disconnect_all(self) -> None:
        """Disconnect from all servers. Used during app shutdown."""
        names = list(self.servers.keys())
        for name in names:
            await self.disconnect(name)

    # -------------------------------------------------------------------------
    # -------------------------------------------------------------------------
    # DISCOVERY METHODS (List Tools, Resources, Prompts)
    # -------------------------------------------------------------------------

    async def get_all_tools(self) -> List[Dict[str, Any]]:
        """
        Aggregate tools from all connected servers concurrently.
        Uses active sessions directly for instant results.
        """
        all_tools = []
        
        async def fetch_tools(server_name, server):
            try:
                response = await asyncio.wait_for(server.session.list_tools(), timeout=5.0)
                return server_name, response.tools
            except Exception as e:
                logger.warning("Active session fetch_tools failed for '%s' (%s), trying transport fallback...", server_name, e)
                try:
                    async with TransportFactory.create_sse_transport(server.url) as (read, write):
                        async with ClientSession(read, write) as session:
                            await asyncio.wait_for(session.initialize(), timeout=5.0)
                            response = await asyncio.wait_for(session.list_tools(), timeout=5.0)
                            return server_name, response.tools
                except Exception as err:
                    logger.error("Could not fetch tools from '%s': %s", server_name, err)
                    return server_name, []

        results = await asyncio.gather(*(fetch_tools(name, srv) for name, srv in list(self.servers.items())))
        
        for server_name, tools in results:
            for tool in tools:
                all_tools.append({
                    "server": server_name,
                    "name": tool.name,
                    "description": tool.description,
                    "inputSchema": tool.inputSchema
                })
                
        return all_tools

    async def get_all_resources(self) -> List[Dict[str, Any]]:
        """Aggregate resources from all connected servers concurrently."""
        all_resources = []
        
        async def fetch_resources(server_name, server):
            try:
                response = await asyncio.wait_for(server.session.list_resources(), timeout=5.0)
                return server_name, response.resources
            except Exception as e:
                logger.warning("Active session fetch_resources failed for '%s' (%s), trying fallback...", server_name, e)
                try:
                    async with TransportFactory.create_sse_transport(server.url) as (read, write):
                        async with ClientSession(read, write) as session:
                            await asyncio.wait_for(session.initialize(), timeout=5.0)
                            response = await asyncio.wait_for(session.list_resources(), timeout=5.0)
                            return server_name, response.resources
                except Exception as err:
                    logger.error("Could not fetch resources from '%s': %s", server_name, err)
                    return server_name, []

        results = await asyncio.gather(*(fetch_resources(name, srv) for name, srv in list(self.servers.items())))
        
        for server_name, resources in results:
            for res in resources:
                all_resources.append({
                    "server": server_name,
                    "uri": str(res.uri),
                    "name": res.name,
                    "description": res.description,
                    "mimeType": res.mimeType
                })
                
        return all_resources

    async def get_all_prompts(self) -> List[Dict[str, Any]]:
        """Aggregate prompts from all connected servers concurrently."""
        all_prompts = []

        async def fetch_prompts(server_name, server):
            try:
                response = await asyncio.wait_for(server.session.list_prompts(), timeout=5.0)
                return server_name, response.prompts
            except Exception as e:
                logger.warning("Active session fetch_prompts failed for '%s' (%s), trying fallback...", server_name, e)
                try:
                    async with TransportFactory.create_sse_transport(server.url) as (read, write):
                        async with ClientSession(read, write) as session:
                            await asyncio.wait_for(session.initialize(), timeout=5.0)
                            response = await asyncio.wait_for(session.list_prompts(), timeout=5.0)
                            return server_name, response.prompts
                except Exception as err:
                    logger.error("Could not fetch prompts from '%s': %s", server_name, err)
                    return server_name, []

        results = await asyncio.gather(*(fetch_prompts(name, srv) for name, srv in list(self.servers.items())))

        for server_name, prompts in results:
            for prompt in prompts:
                args = [{"name": a.name, "description": a.description, "required": a.required} 
                        for a in (prompt.arguments or [])]
                all_prompts.append({
                    "server": server_name,
                    "name": prompt.name,
                    "description": prompt.description,
                    "arguments": args
                })
                
        return all_prompts

    # -------------------------------------------------------------------------
    # EXECUTION METHODS (Call tools, read resources, get prompts)
    # -------------------------------------------------------------------------

    async def call_tool(self, server_name: str, tool_name: str, arguments: dict) -> CallToolResult:
        """Execute a tool on a specific server."""
        if server_name not in self.servers:
            raise ValueError(f"Server '{server_name}' is not connected.")
            
        server = self.servers[server_name]
        logger.info("Calling tool '%s' on server '%s' with args %s", tool_name, server_name, arguments)
        
        try:
            result = await asyncio.wait_for(server.session.call_tool(tool_name, arguments=arguments), timeout=30.0)
        except Exception as e:
            logger.warning("Active session call_tool failed (%s), trying fallback...", e)
            async with TransportFactory.create_sse_transport(server.url) as (read, write):
                async with ClientSession(read, write) as session:
                    await asyncio.wait_for(session.initialize(), timeout=5.0)
                    result = await asyncio.wait_for(session.call_tool(tool_name, arguments=arguments), timeout=30.0)
        
        # Emit an event so the Inspector UI can see the execution
        await self.event_bus.emit("tool.called", {
            "server": server_name,
            "tool": tool_name,
            "arguments": arguments,
            "is_error": result.isError
        })
        
        return result

    async def read_resource(self, server_name: str, uri: str) -> ReadResourceResult:
        """Read a resource from a specific server."""
        if server_name not in self.servers:
            raise ValueError(f"Server '{server_name}' is not connected.")
            
        server = self.servers[server_name]
        try:
            return await asyncio.wait_for(server.session.read_resource(uri), timeout=15.0)
        except Exception as e:
            async with TransportFactory.create_sse_transport(server.url) as (read, write):
                async with ClientSession(read, write) as session:
                    await asyncio.wait_for(session.initialize(), timeout=5.0)
                    return await asyncio.wait_for(session.read_resource(uri), timeout=15.0)

    async def get_prompt(self, server_name: str, prompt_name: str, arguments: dict) -> GetPromptResult:
        """Get a formatted prompt from a specific server."""
        if server_name not in self.servers:
            raise ValueError(f"Server '{server_name}' is not connected.")
            
        server = self.servers[server_name]
        try:
            return await asyncio.wait_for(server.session.get_prompt(prompt_name, arguments=arguments), timeout=15.0)
        except Exception as e:
            async with TransportFactory.create_sse_transport(server.url) as (read, write):
                async with ClientSession(read, write) as session:
                    await asyncio.wait_for(session.initialize(), timeout=5.0)
                    return await asyncio.wait_for(session.get_prompt(prompt_name, arguments=arguments), timeout=15.0)
