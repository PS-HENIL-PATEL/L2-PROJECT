# =============================================================================
# MCP NEXUS — JSON-RPC 2.0 Data Models
# =============================================================================
#
# PURPOSE:
# --------
# Define Pydantic models that represent JSON-RPC 2.0 messages.
# These models are used throughout the application to:
#   1. Validate incoming/outgoing JSON-RPC messages
#   2. Serialize events for the JSON-RPC Inspector
#   3. Display request/response pairs in the UI
#   4. Store RPC history in the event bus
#
# WHY JSON-RPC 2.0?
# -----------------
# MCP uses JSON-RPC 2.0 as its wire protocol. Understanding JSON-RPC
# is ESSENTIAL to understanding MCP. Let's break it down:
#
# JSON-RPC 2.0 defines 4 message types:
#   1. REQUEST    — Client asks server to do something (has "id")
#   2. RESPONSE   — Server replies to a request (has "id" matching request)
#   3. NOTIFICATION — Client sends a message, no reply expected (NO "id")
#   4. BATCH      — Multiple requests/notifications in a single message
#
# WHY NOT REST?
# REST (GET /tools, POST /tools/execute) requires:
#   - Multiple endpoints for each operation
#   - HTTP method semantics (GET vs POST vs PUT)
#   - URL-based routing
#
# JSON-RPC requires:
#   - ONE endpoint
#   - Method name in the message body
#   - Simpler transport (works over stdio, HTTP, WebSocket, anything)
#
# MCP chose JSON-RPC because it's transport-agnostic. The same message
# format works whether you're communicating over stdin/stdout (local process)
# or HTTP (remote server).
#
# HOW JSON-RPC MAPS TO MCP:
# -------------------------
# | MCP Operation       | JSON-RPC Method        | Type         |
# |---------------------|------------------------|--------------|
# | List tools          | tools/list             | Request      |
# | Call a tool         | tools/call             | Request      |
# | List resources      | resources/list         | Request      |
# | Read a resource     | resources/read         | Request      |
# | List prompts        | prompts/list           | Request      |
# | Get a prompt        | prompts/get            | Request      |
# | Initialize          | initialize             | Request      |
# | Ping                | ping                   | Request      |
# | Log message         | notifications/message  | Notification |
# | Progress update     | notifications/progress | Notification |
#
# INTERVIEW QUESTION:
# "What is JSON-RPC 2.0 and why does MCP use it instead of REST?"
# Answer: JSON-RPC is a stateless RPC protocol that uses JSON for encoding.
# MCP uses it because it's transport-agnostic (works over stdio, SSE, HTTP)
# and simpler than REST (one endpoint, method in body). This lets the same
# MCP server communicate over stdio (local) or HTTP (remote) without changes.
#
# DESIGN PATTERN: Data Transfer Object (DTO)
# These models are DTOs — they carry data between layers without business logic.
# =============================================================================

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


# =============================================================================
# ENUMS
# =============================================================================
# WHY Enums?
# Enums prevent typo bugs. Without enums, you'd compare strings:
#   if direction == "incomming"  # Typo! Silent bug.
# With enums:
#   if direction == MessageDirection.INCOMING  # Compiler catches typos.
# =============================================================================

class MessageDirection(str, Enum):
    """
    Direction of a JSON-RPC message.

    WHY str, Enum?
    Inheriting from str makes the enum JSON-serializable by default.
    Pydantic can serialize it as a string ("outgoing") instead of
    requiring custom serializers. This is a common Python pattern.
    """
    OUTGOING = "outgoing"  # Client → Server (requests we send)
    INCOMING = "incoming"  # Server → Client (responses we receive)


class MessageType(str, Enum):
    """
    Type of JSON-RPC 2.0 message.
    Maps directly to the JSON-RPC specification.
    """
    REQUEST = "request"
    RESPONSE = "response"
    NOTIFICATION = "notification"
    ERROR = "error"


# =============================================================================
# JSON-RPC MESSAGE MODELS
# =============================================================================

class RPCRequest(BaseModel):
    """
    Represents a JSON-RPC 2.0 Request object.

    Per the specification (https://www.jsonrpc.org/specification):
    - "jsonrpc" MUST be exactly "2.0"
    - "method" MUST be a string
    - "params" SHOULD be a dict or list (optional)
    - "id" MUST be a string, number, or null

    WHY Pydantic BaseModel?
    Pydantic provides automatic validation, serialization, and documentation.
    If someone creates RPCRequest(jsonrpc="1.0"), Pydantic won't raise an
    error (we don't validate the version here — MCP SDK handles that),
    but the model ensures the structure is always correct.
    """
    jsonrpc: str = Field(default="2.0", description="JSON-RPC protocol version")
    method: str = Field(..., description="The MCP method to invoke (e.g., 'tools/call')")
    params: dict[str, Any] | None = Field(
        default=None,
        description="Method parameters (tool arguments, resource URI, etc.)"
    )
    id: str | int | None = Field(
        default=None,
        description="Request identifier. Null for notifications."
    )


class RPCError(BaseModel):
    """
    Represents a JSON-RPC 2.0 Error object (inside a response).

    Standard error codes:
        -32700  Parse error        (invalid JSON)
        -32600  Invalid Request    (not a valid JSON-RPC request)
        -32601  Method not found   (method doesn't exist)
        -32602  Invalid params     (wrong parameters)
        -32603  Internal error     (server-side error)
    """
    code: int = Field(..., description="Numeric error code")
    message: str = Field(..., description="Human-readable error message")
    data: Any = Field(default=None, description="Additional error context")


class RPCResponse(BaseModel):
    """
    Represents a JSON-RPC 2.0 Response object.

    A response MUST contain either "result" (success) or "error" (failure),
    but NEVER both. The "id" MUST match the request it responds to.
    """
    jsonrpc: str = Field(default="2.0", description="JSON-RPC protocol version")
    result: Any = Field(default=None, description="Method return value (on success)")
    error: RPCError | None = Field(default=None, description="Error object (on failure)")
    id: str | int | None = Field(
        default=None,
        description="Request ID this response corresponds to"
    )

    @property
    def is_success(self) -> bool:
        """Check if this response indicates success (has result, no error)."""
        return self.error is None

    @property
    def is_error(self) -> bool:
        """Check if this response indicates an error."""
        return self.error is not None


# =============================================================================
# RPC LOG ENTRY — For the JSON-RPC Inspector
# =============================================================================

class RPCLogEntry(BaseModel):
    """
    A complete record of a JSON-RPC exchange (request + response).

    This is what the JSON-RPC Inspector displays. Each entry captures:
    - The original request (what was asked)
    - The response (what came back)
    - Metadata (timing, server, direction)

    WHY combine request and response into one entry?
    The Inspector shows matched pairs. Storing them together
    eliminates the need to correlate requests and responses by ID,
    which simplifies the UI code significantly.

    INTERVIEW QUESTION:
    "How would you design a request/response correlation system?"
    Answer: Use the JSON-RPC "id" field. The client generates a unique ID
    for each request, and the server includes the same ID in the response.
    This allows matching even with concurrent requests. Our RPCLogEntry
    pre-correlates them for simpler downstream processing.
    """
    entry_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Unique identifier for this log entry"
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="When this exchange occurred"
    )
    server_name: str = Field(
        default="",
        description="Which MCP server this exchange was with"
    )
    direction: MessageDirection = Field(
        ...,
        description="Whether this was outgoing (request) or incoming (response)"
    )
    message_type: MessageType = Field(
        ...,
        description="The type of JSON-RPC message"
    )
    method: str = Field(
        default="",
        description="The JSON-RPC method name (e.g., 'tools/call')"
    )
    request_data: dict[str, Any] = Field(
        default_factory=dict,
        description="The raw request payload"
    )
    response_data: dict[str, Any] = Field(
        default_factory=dict,
        description="The raw response payload"
    )
    duration_ms: float | None = Field(
        default=None,
        description="Round-trip time in milliseconds"
    )
    is_error: bool = Field(
        default=False,
        description="Whether this exchange resulted in an error"
    )
    error_message: str = Field(
        default="",
        description="Error description if is_error is True"
    )

    class Config:
        """
        Pydantic model configuration.

        WHY json_encoders?
        datetime objects aren't JSON-serializable by default.
        This tells Pydantic to convert them to ISO format strings.
        """
        json_encoders = {
            datetime: lambda v: v.isoformat(),
        }


# =============================================================================
# SERVER STATUS MODEL
# =============================================================================

class ServerStatus(str, Enum):
    """
    Possible states of an MCP server connection.

    This is a state machine:
    DISCONNECTED → CONNECTING → CONNECTED → DISCONNECTING → DISCONNECTED
                                    ↓
                                  ERROR → DISCONNECTED
    """
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    DISCONNECTING = "disconnecting"
    ERROR = "error"


class ServerInfo(BaseModel):
    """
    Information about a registered MCP server.

    This model represents a server in our registry — not the server itself,
    but our KNOWLEDGE about it (name, how to connect, current status).
    """
    name: str = Field(..., description="Human-readable server name")
    description: str = Field(default="", description="What this server does")
    command: str = Field(
        default="",
        description="Command to start the server (for stdio transport)"
    )
    args: list[str] = Field(
        default_factory=list,
        description="Command arguments"
    )
    url: str = Field(
        default="",
        description="Server URL (for SSE/HTTP transport)"
    )
    transport_type: str = Field(
        default="stdio",
        description="Transport type: stdio | sse | streamable_http"
    )
    status: ServerStatus = Field(
        default=ServerStatus.DISCONNECTED,
        description="Current connection status"
    )
    tools_count: int = Field(default=0, description="Number of tools available")
    resources_count: int = Field(default=0, description="Number of resources available")
    prompts_count: int = Field(default=0, description="Number of prompts available")
    connected_at: datetime | None = Field(
        default=None,
        description="When the connection was established"
    )
    error_message: str = Field(
        default="",
        description="Last error message if status is ERROR"
    )
