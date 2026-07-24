# =============================================================================
# MCP NEXUS — Event Bus Unit Tests
# =============================================================================
#
# PURPOSE:
# --------
# Test the EventBus class to ensure events are published, subscribed to,
# and stored in history correctly.
#
# TESTING PHILOSOPHY:
# -------------------
# Each test should test ONE behavior. Test names should read like
# documentation: "test_emit_event_stores_in_history" tells you
# exactly what behavior is being verified.
#
# PATTERN: Arrange → Act → Assert (AAA)
# Every test follows this structure:
# 1. ARRANGE: Set up the test conditions
# 2. ACT: Perform the action being tested
# 3. ASSERT: Verify the expected outcome
# =============================================================================

import asyncio

import pytest

from app.core.event_bus import Event, EventBus


class TestEventBus:
    """Test suite for the EventBus class."""

    @pytest.fixture
    def bus(self) -> EventBus:
        """Fresh EventBus for each test."""
        return EventBus(max_history=10)

    @pytest.mark.asyncio
    async def test_emit_event_stores_in_history(self, bus: EventBus) -> None:
        """Emitting an event should store it in history."""
        # Act
        event = await bus.emit("test.event", {"key": "value"})

        # Assert
        assert bus.event_count == 1
        history = bus.get_history()
        assert len(history) == 1
        assert history[0].event_type == "test.event"
        assert history[0].data == {"key": "value"}
        assert history[0].event_id == event.event_id

    @pytest.mark.asyncio
    async def test_subscribe_handler_receives_event(self, bus: EventBus) -> None:
        """A subscribed handler should receive emitted events."""
        received_events: list[Event] = []

        async def handler(event: Event) -> None:
            received_events.append(event)

        # Arrange
        bus.subscribe("test.event", handler)

        # Act
        await bus.emit("test.event", {"data": 42})
        await asyncio.sleep(0.05)  # Allow async handler to complete

        # Assert
        assert len(received_events) == 1
        assert received_events[0].data == {"data": 42}

    @pytest.mark.asyncio
    async def test_handler_not_called_for_other_events(self, bus: EventBus) -> None:
        """A handler should NOT receive events for other types."""
        received: list[Event] = []

        async def handler(event: Event) -> None:
            received.append(event)

        bus.subscribe("type_a", handler)
        await bus.emit("type_b", {"data": "should not receive"})
        await asyncio.sleep(0.05)

        assert len(received) == 0

    @pytest.mark.asyncio
    async def test_wildcard_handler_receives_all_events(self, bus: EventBus) -> None:
        """A wildcard (*) handler should receive ALL events."""
        received: list[Event] = []

        async def handler(event: Event) -> None:
            received.append(event)

        bus.subscribe("*", handler)
        await bus.emit("type_a", {})
        await bus.emit("type_b", {})
        await asyncio.sleep(0.05)

        assert len(received) == 2

    @pytest.mark.asyncio
    async def test_history_respects_max_limit(self, bus: EventBus) -> None:
        """History should not exceed max_history entries."""
        for i in range(20):
            await bus.emit("test", {"i": i})

        assert bus.event_count == 10  # max_history = 10

    @pytest.mark.asyncio
    async def test_get_history_filters_by_type(self, bus: EventBus) -> None:
        """get_history with event_type should return only matching events."""
        await bus.emit("type_a", {"data": "a"})
        await bus.emit("type_b", {"data": "b"})
        await bus.emit("type_a", {"data": "a2"})

        history_a = bus.get_history(event_type="type_a")
        assert len(history_a) == 2
        assert all(e.event_type == "type_a" for e in history_a)

    @pytest.mark.asyncio
    async def test_clear_history(self, bus: EventBus) -> None:
        """clear_history should remove all stored events."""
        await bus.emit("test", {})
        assert bus.event_count == 1

        bus.clear_history()
        assert bus.event_count == 0

    @pytest.mark.asyncio
    async def test_handler_exception_does_not_crash_bus(self, bus: EventBus) -> None:
        """A failing handler should not prevent other handlers from running."""
        received: list[Event] = []

        async def bad_handler(event: Event) -> None:
            raise RuntimeError("I'm broken!")

        async def good_handler(event: Event) -> None:
            received.append(event)

        bus.subscribe("test", bad_handler)
        bus.subscribe("test", good_handler)

        await bus.emit("test", {"data": "hello"})
        await asyncio.sleep(0.05)

        # Good handler should still receive the event
        assert len(received) == 1

    @pytest.mark.asyncio
    async def test_get_history_newest_first(self, bus: EventBus) -> None:
        """get_history should return newest events first."""
        await bus.emit("test", {"order": 1})
        await bus.emit("test", {"order": 2})
        await bus.emit("test", {"order": 3})

        history = bus.get_history()
        assert history[0].data["order"] == 3  # Newest first
        assert history[2].data["order"] == 1  # Oldest last
