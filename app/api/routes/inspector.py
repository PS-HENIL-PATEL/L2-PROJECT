# =============================================================================
# MCP NEXUS — Inspector API Router
# =============================================================================
#
# PURPOSE:
# --------
# API endpoints for retrieving and streaming JSON-RPC logs to the frontend UI.
#
# Server-Sent Events (SSE):
# -------------------------
# We use FastAPI's `StreamingResponse` to push real-time logs to the frontend
# without requiring the frontend to poll the server constantly.
# =============================================================================

import asyncio
import json
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from app.api.dependencies import get_rpc_logger
from app.logging.rpc_logger import RPCLogger

router = APIRouter(prefix="/inspector", tags=["Inspector"])


@router.get("/history")
async def get_log_history(
    rpc_logger: RPCLogger = Depends(get_rpc_logger)
) -> List[Dict[str, Any]]:
    """Get the recent history of JSON-RPC interactions."""
    return rpc_logger.get_history()


@router.get("/stream")
async def stream_logs(
    request: Request,
    rpc_logger: RPCLogger = Depends(get_rpc_logger)
) -> StreamingResponse:
    """
    Stream real-time logs to the client using Server-Sent Events (SSE).
    
    This is an async generator that yields events continuously.
    If the client disconnects, the generator handles cleanup.
    """
    
    async def event_generator():
        # Subscribe to the logger to get a dedicated Queue
        queue = await rpc_logger.subscribe()
        try:
            while True:
                # If the client disconnected, request.is_disconnected() might be true
                if await request.is_disconnected():
                    break
                
                # Wait for the next log entry to arrive in our queue
                # We use a small timeout so we can periodically check for disconnects
                try:
                    # async with timeout doesn't exist natively like this in pure asyncio without block,
                    # we use asyncio.wait_for
                    log_entry = await asyncio.wait_for(queue.get(), timeout=2.0)
                    
                    # Format as SSE (Server-Sent Event)
                    # Format must be: `data: {json}\n\n`
                    yield f"data: {json.dumps(log_entry)}\n\n"
                    
                except asyncio.TimeoutError:
                    # Just an idle timeout, yield a comment to keep the connection alive
                    yield ": keepalive\n\n"
                    
        finally:
            # CLEANUP: Always remove the queue when the client disconnects
            # This prevents memory leaks!
            rpc_logger.unsubscribe(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream"
    )
