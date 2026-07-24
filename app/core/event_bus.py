# =============================================================================
# MCP NEXUS — In-Memory Event Bus (Pub/Sub)
# =============================================================================
#
# PURPOSE:
# --------
# The Event Bus enables DECOUPLED communication between modules.
# When the MCP Client sends a JSON-RPC request, the Event Bus broadcasts
# the event to all interested listeners (the RPC logger, the UI updater,
# the request flow visualizer) WITHOUT the client knowing about any of them.
#
# REAL-WORLD ANALOGY:
# -------------------
# Think of a newspaper delivery system:
#   - The PUBLISHER (MCP Client) writes a newspaper (event)
#   - The SUBSCRIBERS (Logger, UI, Inspector) receive copies
#   - The publisher doesn't know or care who reads the newspaper
#   - Adding a new subscriber doesn't require changing the publisher
#
# This is the Observer/Publish-Subscribe design pattern.
#
# WHY NOT direct function calls?
# ------------------------------
# Without Event Bus:
#   async def send_request(self, request):
#       response = await self._session.call(request)
#       self.logger.log(request, response)           # Coupled!
#       self.inspector.record(request, response)      # Coupled!
#       self.flow_viz.update(request, response)       # Coupled!
#       return response
#
# With Event Bus:
#   async def send_request(self, request):
#       response = await self._session.call(request)
#       self.event_bus.emit("rpc.response", {request, response})  # Decoupled!
#       return response
#
# The difference? Adding a new listener (say, a metrics collector) requires
# ZERO changes to the send_request function. This is the Open/Closed Principle.
#
# HOW COMPANIES IMPLEMENT THIS:
# ----------------------------
# - Google uses Pub/Sub (Cloud Pub/Sub) for distributed events
# - AWS uses EventBridge and SNS/SQS
# - In-process, Python's asyncio makes this elegant with callbacks
# Our implementation is a simplified in-memory version of these patterns.
#
# DESIGN PATTERN: Observer / Publish-Subscribe
#
# INTERVIEW QUESTION:
# "What's the difference between Observer and Pub/Sub patterns?"
# Answer: Both decouple producers from consumers. The key difference:
#   - Observer: Subject directly notifies observers (tight coupling to interface)
#   - Pub/Sub: An intermediary (event bus/broker) routes messages by topic
#     (looser coupling — publisher and subscriber don't know about each other)
# We implement Pub/Sub because it's more flexible and extensible.
# =============================================================================

import asyncio
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Coroutine
from uuid import uuid4

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Type alias for event handler functions.
# Each handler is an async function that accepts an Event and returns nothing.
# WHY async handlers?
# MCP operations are async. If a handler needs to write to a database or
# call an external service, it must be async to avoid blocking the event loop.
# ---------------------------------------------------------------------------
EventHandler = Callable[["Event"], Coroutine[Any, Any, None]]


@dataclass
class Event:
    """
    Represents an event in the system.

    WHY a dataclass?
    Dataclasses auto-generate __init__, __repr__, __eq__ from field definitions.
    This eliminates boilerplate while maintaining type safety.
    We get a clean, immutable-ish event object with minimal code.

    WHY these fields?
    - event_type: The "topic" — subscribers filter by this (e.g., "rpc.request")
    - data: The payload — flexible dict for any event-specific data
    - timestamp: When the event occurred — critical for debugging and ordering
    - event_id: Unique identifier — for deduplication and tracing

    INTERVIEW QUESTION:
    "What is a dataclass and when would you use it instead of a regular class?"
    Answer: Dataclasses (PEP 557) automatically generate boilerplate methods
    (__init__, __repr__, __eq__) from field definitions. Use them for data
    containers — objects that primarily hold data rather than behavior.
    Use regular classes when you need complex initialization logic,
    inheritance hierarchies, or when fields shouldn't be directly accessible.
    """

    event_type: str
    data: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    event_id: str = field(default_factory=lambda: str(uuid4()))


class EventBus:
    """
    In-memory publish-subscribe event bus.

    This is the central nervous system of MCP Nexus. Components emit events
    (publish), and other components react to them (subscribe).

    Thread Safety:
    This implementation is NOT thread-safe. It's designed for single-process
    asyncio applications (which is how FastAPI runs). For multi-process
    deployments, you'd replace this with Redis Pub/Sub or a message broker.

    Usage:
        bus = EventBus()

        # Subscribe to events
        async def on_rpc_request(event: Event):
            print(f"RPC Request: {event.data}")

        bus.subscribe("rpc.request", on_rpc_request)

        # Publish events
        await bus.emit("rpc.request", {"method": "tools/list"})
    """

    def __init__(self, max_history: int = 1000) -> None:
        """
        Initialize the event bus.

        Args:
            max_history: Maximum number of events to keep in memory.
                         WHY a limit? Without it, a long-running application
                         would consume unlimited memory. 1000 events is enough
                         for debugging while preventing memory leaks.
                         In production, you'd persist events to a database
                         instead of keeping them in memory.
        """
        # ---------------------------------------------------------------------------
        # WHY defaultdict(list)?
        # A regular dict would require checking `if key in dict` before appending.
        # defaultdict automatically creates an empty list for new keys.
        # This is a Pythonic pattern that reduces boilerplate.
        # ---------------------------------------------------------------------------
        self._handlers: dict[str, list[EventHandler]] = defaultdict(list)

        # Event history for the JSON-RPC Inspector and Request Flow Visualizer.
        # WHY store history here?
        # The event bus is the ONE place where ALL events flow through.
        # Storing history here means any module can query past events
        # without implementing its own storage.
        self._history: list[Event] = []
        self._max_history = max_history

        # Wildcard handlers — subscribe to ALL events.
        # WHY? The logging system needs to capture EVERY event,
        # regardless of type. Wildcard subscriptions enable this.
        self._wildcard_handlers: list[EventHandler] = []

    def subscribe(self, event_type: str, handler: EventHandler) -> str:
        """
        Subscribe a handler to a specific event type.

        Args:
            event_type: The event type to listen for (e.g., "rpc.request").
                        Use "*" to subscribe to ALL events.
            handler: Async function to call when the event occurs.

        Returns:
            A subscription ID that can be used to unsubscribe.

        WHY return a subscription ID?
        Without it, unsubscribing requires passing the exact same function
        reference, which is error-prone. An ID is explicit and reliable.
        """
        subscription_id = str(uuid4())

        if event_type == "*":
            self._wildcard_handlers.append(handler)
            logger.debug("Wildcard handler subscribed: %s", subscription_id)
        else:
            self._handlers[event_type].append(handler)
            logger.debug("Handler subscribed to '%s': %s", event_type, subscription_id)

        return subscription_id

    def unsubscribe(self, event_type: str, handler: EventHandler) -> None:
        """
        Remove a handler from an event type.

        Args:
            event_type: The event type to unsubscribe from.
            handler: The handler function to remove.
        """
        if event_type == "*":
            if handler in self._wildcard_handlers:
                self._wildcard_handlers.remove(handler)
        elif event_type in self._handlers:
            if handler in self._handlers[event_type]:
                self._handlers[event_type].remove(handler)

    async def emit(self, event_type: str, data: dict[str, Any] | None = None) -> Event:
        """
        Publish an event to all subscribers.

        This is the core method. It:
        1. Creates an Event object with timestamp and unique ID
        2. Stores it in history (for Inspector/Visualizer)
        3. Notifies all type-specific handlers
        4. Notifies all wildcard handlers
        5. Returns the event (for chaining or reference)

        Args:
            event_type: The event type (e.g., "rpc.request", "server.connected")
            data: Event payload dictionary

        Returns:
            The created Event object.

        WHY async?
        Handlers might perform I/O (database writes, network calls).
        Using async ensures the event loop isn't blocked.

        WHY fire-and-forget with asyncio.create_task?
        We DON'T want a slow handler to block the emitter.
        If the RPC logger is slow, the MCP client shouldn't wait for it.
        create_task schedules the handler to run concurrently.

        TRADE-OFF:
        Fire-and-forget means we lose error propagation from handlers.
        If a handler crashes, the emitter won't know. We mitigate this
        by catching exceptions inside _safe_call and logging them.
        """
        event = Event(event_type=event_type, data=data or {})

        # Store in history (with overflow protection)
        self._history.append(event)
        if len(self._history) > self._max_history:
            # Remove oldest events when history is full.
            # WHY not use a deque? We could, but list slicing is simpler
            # and the performance difference is negligible at 1000 items.
            self._history = self._history[-self._max_history:]

        # Notify type-specific handlers
        handlers = self._handlers.get(event_type, [])
        for handler in handlers:
            asyncio.create_task(self._safe_call(handler, event))

        # Notify wildcard handlers
        for handler in self._wildcard_handlers:
            asyncio.create_task(self._safe_call(handler, event))

        logger.debug(
            "Event emitted: type=%s, id=%s, handlers=%d",
            event_type,
            event.event_id[:8],  # Short ID for readability
            len(handlers) + len(self._wildcard_handlers),
        )

        return event

    async def _safe_call(self, handler: EventHandler, event: Event) -> None:
        """
        Safely invoke a handler, catching and logging any exceptions.

        WHY this wrapper?
        A crashing handler should NEVER bring down the event bus.
        This follows the Robustness Principle (Postel's Law):
        "Be conservative in what you send, liberal in what you accept."

        If we didn't catch exceptions here, one buggy handler would
        crash the entire asyncio task and potentially lose events.
        """
        try:
            await handler(event)
        except Exception:
            logger.exception(
                "Event handler '%s' failed for event '%s'",
                handler.__name__,
                event.event_type,
            )

    def get_history(
        self,
        event_type: str | None = None,
        limit: int = 100,
    ) -> list[Event]:
        """
        Retrieve recent events from history.

        Args:
            event_type: Filter by event type (None = all events)
            limit: Maximum number of events to return

        Returns:
            List of events, newest first.

        WHY newest first?
        Users typically want to see the most recent events.
        The JSON-RPC Inspector and Logs page will display them
        in reverse chronological order.
        """
        if event_type:
            filtered = [e for e in self._history if e.event_type == event_type]
        else:
            filtered = self._history.copy()

        # Return newest first, limited to requested count
        return list(reversed(filtered[-limit:]))

    def clear_history(self) -> None:
        """Clear all stored events. Useful for testing and UI resets."""
        self._history.clear()

    @property
    def event_count(self) -> int:
        """Total number of events in history."""
        return len(self._history)

    @property
    def registered_event_types(self) -> list[str]:
        """List all event types that have at least one subscriber."""
        return list(self._handlers.keys())


# =============================================================================
# GLOBAL EVENT BUS INSTANCE
# =============================================================================
# WHY a module-level singleton?
# The event bus must be shared across ALL modules in the application.
# Module-level instantiation in Python guarantees a single instance
# because Python caches module objects after first import.
#
# WHY NOT dependency injection here?
# For the event bus specifically, DI would add complexity without benefit.
# The event bus is a cross-cutting concern (like logging) — it's used
# everywhere, and injecting it into every function would be tedious.
# FastAPI's Depends() will reference this instance for API routes.
# =============================================================================
event_bus = EventBus()
