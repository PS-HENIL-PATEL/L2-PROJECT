# =============================================================================
# MCP NEXUS — Transport Factory
# =============================================================================
#
# PURPOSE:
# --------
# Creates MCP transport connections (SSE or Stdio) based on configuration.
#
# DESIGN PATTERN: FACTORY METHOD
# ------------------------------
# In OOP, a Factory is an object or function that creates other objects.
#
# WHY USE A FACTORY HERE?
# 1. Abstraction: The rest of the application shouldn't care *how* a transport
#    is created, just that it gets a working transport.
# 2. Open/Closed Principle: If we add a new transport type (e.g., WebSockets),
#    we only change the Factory, not the places that use transports.
# 3. Complexity Isolation: SSE transports require creating a client session,
#    handling URLs, etc. The Factory hides this complexity.
#
# HOW MCP TRANSPORTS WORK:
# ------------------------
# A "Transport" in MCP is the physical layer that sends JSON-RPC messages.
# The official `mcp` SDK provides two built-in client transports:
#   - stdio_client: Communicates via stdin/stdout with a subprocess.
#   - sse_client: Communicates via HTTP POST (client->server) and
#     Server-Sent Events (server->client).
# =============================================================================

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from mcp.client.sse import sse_client
from mcp.client.stdio import stdio_client, StdioServerParameters

logger = logging.getLogger(__name__)


class TransportFactory:
    """
    Factory for creating MCP client transports.
    
    This class only contains static methods because it doesn't need
    to hold state — it's just a pure function that returns a transport.
    """

    @staticmethod
    @asynccontextmanager
    async def create_sse_transport(url: str) -> AsyncGenerator:
        """
        Create a Server-Sent Events (SSE) transport connection.
        
        WHY an async context manager?
        Transports hold network connections open. Using `async with`
        ensures the connection is cleanly closed when we're done,
        even if an exception occurs (preventing connection leaks).
        
        Args:
            url: The base URL of the SSE server (e.g., http://127.0.0.1:8010)
        """
        # FastMCP sets up the SSE endpoint at /sse by default
        sse_url = f"{url.rstrip('/')}/sse"
        logger.debug("Creating SSE transport to %s", sse_url)
        
        try:
            # sse_client is a context manager provided by the mcp SDK
            async with sse_client(sse_url, timeout=30.0, sse_read_timeout=600.0) as (read_stream, write_stream):
                logger.debug("SSE transport connected to %s", sse_url)
                # We yield the streams to the caller
                # The connection stays open while the caller uses the streams
                yield read_stream, write_stream
                
        except Exception as e:
            logger.error("Failed to connect to SSE server at %s: %s", sse_url, e)
            raise

    @staticmethod
    @asynccontextmanager
    async def create_stdio_transport(command: str, args: list[str]) -> AsyncGenerator:
        """
        Create a Standard I/O transport by launching a subprocess.
        
        This isn't used in our demo (we use SSE for the FastAPI integration),
        but we include it to demonstrate a complete Factory pattern implementation.
        
        Args:
            command: The executable to run (e.g., "python", "node")
            args: Arguments for the executable
        """
        logger.debug("Creating Stdio transport: %s %s", command, " ".join(args))
        
        server_params = StdioServerParameters(
            command=command,
            args=args,
            env=None
        )
        
        try:
            async with stdio_client(server_params) as (read_stream, write_stream):
                logger.debug("Stdio transport connected: %s", command)
                yield read_stream, write_stream
        except Exception as e:
            logger.error("Failed to start stdio server '%s': %s", command, e)
            raise
