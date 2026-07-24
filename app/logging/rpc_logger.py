# =============================================================================
# MCP NEXUS — RPC Logger
# =============================================================================
#
# PURPOSE:
# --------
# Captures and stores JSON-RPC interactions (and other system events) for
# the Inspector UI. This is an Observer that listens to the EventBus.
#
# DESIGN PATTERN: OBSERVER
# ------------------------
# The RPC Logger is an Observer. It subscribes to topics on the EventBus.
# When the ClientManager (the Subject) emits an event, the logger receives
# it without the ClientManager needing to know the logger exists.
# =============================================================================

import asyncio
import logging
from collections import deque
from datetime import datetime
from typing import Any, Dict, List

from app.core.event_bus import EventBus

logger = logging.getLogger(__name__)


class RPCLogger:
    def __init__(self, event_bus: EventBus, max_history: int = 1000):
        self.event_bus = event_bus
        # We use a deque with a maxlen so we don't leak memory indefinitely.
        # It automatically drops the oldest items when it reaches max_history.
        self.history: deque[Dict[str, Any]] = deque(maxlen=max_history)
        self.listeners: List[asyncio.Queue] = []
        
        # Subscribe to relevant events
        # In a real system, you might want to hook deeply into the ClientSession
        # to intercept raw JSON-RPC strings, but for this demo, we use high-level
        # events emitted by our ClientManager.
        self.event_bus.subscribe("tool.called", self._on_tool_called)
        self.event_bus.subscribe("client.connected", self._on_client_event)
        self.event_bus.subscribe("client.disconnected", self._on_client_event)

    async def _log_event(self, event_type: str, data: Dict[str, Any]) -> None:
        """Internal helper to store an event and notify listeners."""
        log_entry = {
            "id": f"{datetime.utcnow().timestamp()}-{len(self.history)}",
            "timestamp": datetime.utcnow().isoformat(),
            "type": event_type,
            "data": data
        }
        
        # Store in memory history
        self.history.append(log_entry)
        
        # Notify all active SSE streaming listeners (like the frontend UI)
        # We make a copy of the list so we don't break if a listener disconnects
        # while we are iterating.
        for queue in list(self.listeners):
            try:
                # Use put_nowait so we don't block the event bus if a listener is slow
                queue.put_nowait(log_entry)
            except asyncio.QueueFull:
                logger.warning("A listener queue is full, dropping log entry")

    async def _on_tool_called(self, event: Any) -> None:
        await self._log_event("jsonrpc.tool_call", event.data)

    async def _on_client_event(self, event: Any) -> None:
        # data contains the original event details
        await self._log_event("system.client_state", event.data)

    def get_history(self) -> List[Dict[str, Any]]:
        """Return the current log history (newest first)."""
        return list(reversed(self.history))

    async def subscribe(self) -> asyncio.Queue:
        """
        Create a new queue for streaming logs (e.g. for Server-Sent Events).
        """
        # Create a bounded queue to prevent memory leaks if the consumer is slow
        queue = asyncio.Queue(maxsize=100)
        self.listeners.append(queue)
        logger.debug("Added new log listener. Total: %d", len(self.listeners))
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        """Remove a listener queue."""
        if queue in self.listeners:
            self.listeners.remove(queue)
            logger.debug("Removed log listener. Total: %d", len(self.listeners))
