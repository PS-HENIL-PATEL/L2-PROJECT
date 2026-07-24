# =============================================================================
# MCP NEXUS — Time Helper Utilities
# =============================================================================
#
# PURPOSE:
# --------
# Centralize timestamp formatting and time calculations.
# Used by the event bus, RPC logger, and UI components.
#
# WHY UTC EVERYWHERE?
# -------------------
# Timestamps should ALWAYS be stored in UTC, then converted to local time
# for display. This prevents bugs when:
#   - The server is in UTC but the user is in IST
#   - Daylight saving time changes
#   - Comparing timestamps from different time zones
#
# INDUSTRY STANDARD: Store UTC, display local.
# =============================================================================

from datetime import datetime, timezone


def utc_now() -> datetime:
    """
    Get the current UTC timestamp.

    WHY this wrapper instead of datetime.now(timezone.utc)?
    1. Shorter to call: utc_now() vs datetime.now(timezone.utc)
    2. Single place to change if we ever need to mock time in tests
    3. Ensures we NEVER accidentally use datetime.now() (which returns
       naive datetime without timezone — a common and dangerous bug)

    INTERVIEW QUESTION:
    "What's the difference between naive and aware datetime in Python?"
    Answer: A naive datetime has no timezone info (datetime.now()).
    An aware datetime includes timezone (datetime.now(timezone.utc)).
    Naive datetimes are ambiguous — "10:30 AM" in which timezone?
    Always use aware datetimes in production code.
    """
    return datetime.now(timezone.utc)


def format_timestamp(dt: datetime, fmt: str = "%Y-%m-%d %H:%M:%S UTC") -> str:
    """
    Format a datetime object to a human-readable string.

    Args:
        dt: The datetime to format.
        fmt: strftime format string.

    Returns:
        Formatted timestamp string.
    """
    return dt.strftime(fmt)


def format_iso(dt: datetime) -> str:
    """
    Format a datetime as ISO 8601 string.

    ISO 8601 is the universal standard for timestamp interchange.
    Example: "2025-01-15T10:30:00+00:00"
    """
    return dt.isoformat()


def ms_since(start: datetime) -> float:
    """
    Calculate milliseconds elapsed since a given start time.

    Useful for measuring request/response duration:
        start = utc_now()
        response = await make_request()
        duration = ms_since(start)  # e.g., 42.5 ms
    """
    delta = utc_now() - start
    return delta.total_seconds() * 1000


def format_duration(ms: float) -> str:
    """
    Format a duration in milliseconds to a human-readable string.

    Examples:
        0.5    → "0.50ms"
        42.5   → "42.50ms"
        1500.0 → "1.50s"
        90000  → "1m 30.00s"
    """
    if ms < 1000:
        return f"{ms:.2f}ms"
    seconds = ms / 1000
    if seconds < 60:
        return f"{seconds:.2f}s"
    minutes = int(seconds // 60)
    remaining = seconds % 60
    return f"{minutes}m {remaining:.2f}s"
