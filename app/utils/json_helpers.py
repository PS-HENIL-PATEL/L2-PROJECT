# =============================================================================
# MCP NEXUS — JSON Helper Utilities
# =============================================================================
#
# PURPOSE:
# --------
# Centralize JSON serialization/deserialization logic.
# Several parts of the application need to convert Python objects to/from JSON:
#   - Event bus (serializing events)
#   - RPC Inspector (displaying request/response payloads)
#   - API layer (returning JSON responses)
#
# WHY a separate module?
# ----------------------
# Python's json.dumps() can't handle datetime, UUID, Enum, Path, etc.
# Instead of writing custom serializers in 10 different files, we write
# ONE custom encoder here and use it everywhere. This is DRY in action.
#
# INTERVIEW QUESTION:
# "How does Python's json module handle non-serializable types?"
# Answer: It raises TypeError. You must provide a custom JSONEncoder
# or a 'default' function that converts unsupported types to JSON-safe
# types (strings, dicts, lists, numbers, booleans, null).
# =============================================================================

import json
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any
from uuid import UUID


class MCPJSONEncoder(json.JSONEncoder):
    """
    Custom JSON encoder that handles Python types not natively JSON-serializable.

    Supported types:
        datetime  → ISO 8601 string ("2025-01-15T10:30:00+00:00")
        UUID      → String representation
        Enum      → Enum value
        Path      → String representation
        set       → List
        bytes     → UTF-8 string (or Base64 for binary)

    WHY extend JSONEncoder instead of using default=?
    A class-based encoder is reusable and can be passed to json.dumps():
        json.dumps(data, cls=MCPJSONEncoder)
    A function-based default would need to be passed every time.
    """

    def default(self, obj: Any) -> Any:
        """
        Convert non-serializable objects to JSON-safe types.

        This method is called by json.dumps() when it encounters
        an object it can't serialize. We check the type and convert it.
        """
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, UUID):
            return str(obj)
        if isinstance(obj, Enum):
            return obj.value
        if isinstance(obj, Path):
            return str(obj)
        if isinstance(obj, set):
            return list(obj)
        if isinstance(obj, bytes):
            # Attempt UTF-8 decode; fall back to repr for binary data
            try:
                return obj.decode("utf-8")
            except UnicodeDecodeError:
                return repr(obj)

        # Fall back to the parent class, which raises TypeError
        return super().default(obj)


def to_json(data: Any, pretty: bool = False) -> str:
    """
    Serialize Python data to a JSON string using our custom encoder.

    Args:
        data: Any Python object (dict, list, Pydantic model, etc.)
        pretty: If True, output is indented for readability.

    Returns:
        JSON string.

    Usage:
        to_json({"timestamp": datetime.now()})
        # '{"timestamp": "2025-01-15T10:30:00"}'
    """
    indent = 2 if pretty else None
    return json.dumps(data, cls=MCPJSONEncoder, indent=indent, ensure_ascii=False)


def from_json(json_str: str) -> Any:
    """
    Parse a JSON string to Python objects.

    WHY wrap json.loads()?
    Consistency. If we ever need to add custom deserialization logic
    (like parsing ISO strings back to datetime), we add it here once
    instead of updating every json.loads() call across the codebase.
    """
    return json.loads(json_str)


def safe_serialize(obj: Any) -> Any:
    """
    Safely convert any object to a JSON-serializable form.

    Unlike to_json(), this returns a Python dict/list (not a string).
    Useful when you need to store data in Pydantic models or databases.

    WHY this function?
    Sometimes you have a mix of serializable and non-serializable objects
    in a dict. This function does a round-trip through JSON to ensure
    everything is JSON-safe, without raising exceptions.
    """
    try:
        return json.loads(to_json(obj))
    except (TypeError, ValueError):
        return str(obj)
