# =============================================================================
# MCP NEXUS — Custom Exception Hierarchy
# =============================================================================
#
# PURPOSE:
# --------
# Define a structured hierarchy of application-specific exceptions.
# This replaces generic Python exceptions (ValueError, RuntimeError) with
# domain-specific exceptions that carry meaningful context.
#
# WHY CUSTOM EXCEPTIONS?
# ----------------------
# Real-world analogy: When a doctor says "you have a bacterial infection,"
# that's more useful than "something's wrong." Similarly:
#   - ValueError("bad input")         → USELESS for debugging
#   - ToolExecutionError("add", ...)  → EXACTLY what broke and where
#
# HOW COMPANIES DO THIS:
# ----------------------
# Every production system at Google, AWS, and Anthropic has a custom exception
# hierarchy. The MCP SDK itself defines MCPError, with subtypes for each
# JSON-RPC error code (-32700, -32600, etc.). We follow the same pattern.
#
# DESIGN PRINCIPLE:
# ----------------
# Exception Hierarchy follows the Open/Closed Principle:
#   - OPEN for extension: Add new exception types without modifying existing ones
#   - CLOSED for modification: Existing catch blocks don't need to change
#
# HIERARCHY:
# MCPNexusError (base — catch-all for our app)
# ├── ConfigurationError      (config/env problems)
# ├── ServerError              (MCP server problems)
# │   ├── ServerConnectionError   (can't connect)
# │   ├── ServerNotFoundError     (unknown server)
# │   └── ServerTimeoutError      (connection timed out)
# ├── ClientError              (MCP client problems)
# ├── ToolError                (tool-related problems)
# │   ├── ToolNotFoundError       (tool doesn't exist)
# │   └── ToolExecutionError      (tool failed during execution)
# ├── ResourceError            (resource-related problems)
# │   └── ResourceNotFoundError   (resource doesn't exist)
# ├── PromptError              (prompt-related problems)
# │   └── PromptNotFoundError     (prompt doesn't exist)
# └── RPCError                 (JSON-RPC protocol errors)
#
# INTERVIEW QUESTION:
# "Why create a custom exception hierarchy instead of using built-in exceptions?"
# Answer: Custom exceptions provide:
#   1. Domain-specific context (which server? which tool?)
#   2. Structured error handling (catch ServerError vs ToolError separately)
#   3. HTTP status code mapping (each exception maps to an HTTP status)
#   4. Consistent error response format across the API
#   5. Better observability (log analysis, error tracking)
# =============================================================================

from typing import Any


class MCPNexusError(Exception):
    """
    Base exception for all MCP Nexus application errors.

    WHY a base class?
    Any part of the application can catch MCPNexusError to handle
    ALL application errors uniformly, while still being able to
    catch specific subtypes for granular handling.

    Example:
        try:
            result = await tool_service.execute(...)
        except ToolNotFoundError:
            # Handle specific case: tool doesn't exist
            return 404
        except MCPNexusError:
            # Handle any other app error generically
            return 500
    """

    def __init__(
        self,
        message: str,
        *,  # Force keyword arguments after this point
        details: dict[str, Any] | None = None,
        status_code: int = 500,
    ) -> None:
        """
        Initialize with structured error information.

        Args:
            message: Human-readable error description.
            details: Additional context (server name, tool args, etc.)
                     WHY a dict? Structured data is easier to log, serialize,
                     and display in the UI than free-form strings.
            status_code: HTTP status code for API error responses.
                         WHY here? This couples the exception to HTTP semantics,
                         but the trade-off is worth it: the error handler in
                         FastAPI middleware can read this directly.
        """
        super().__init__(message)
        self.message = message
        self.details = details or {}
        self.status_code = status_code

    def to_dict(self) -> dict[str, Any]:
        """
        Serialize the error to a dictionary for API responses.

        WHY this method?
        FastAPI's error handlers need to return JSON. This method
        provides a consistent format across ALL error types.
        """
        return {
            "error": {
                "type": self.__class__.__name__,
                "message": self.message,
                "details": self.details,
            }
        }


# =============================================================================
# CONFIGURATION ERRORS
# When the application can't start due to misconfiguration.
# =============================================================================

class ConfigurationError(MCPNexusError):
    """
    Raised when application configuration is invalid.

    Examples:
        - Missing required environment variable
        - Invalid port number
        - .env file not found
    """

    def __init__(self, message: str, **kwargs: Any) -> None:
        super().__init__(message, status_code=500, **kwargs)


# =============================================================================
# SERVER ERRORS
# When something goes wrong with MCP server connections.
# =============================================================================

class ServerError(MCPNexusError):
    """Base exception for MCP server-related errors."""

    def __init__(self, message: str, *, server_name: str = "", **kwargs: Any) -> None:
        super().__init__(
            message,
            details={"server_name": server_name, **kwargs.get("details", {})},
            status_code=kwargs.get("status_code", 500),
        )


class ServerConnectionError(ServerError):
    """
    Raised when the client cannot connect to an MCP server.

    WHY separate from ServerError?
    Connection failures are transient — retrying might work.
    Server configuration errors are permanent — retrying won't help.
    Different exception types let us implement different retry strategies.
    """

    def __init__(self, server_name: str, reason: str = "") -> None:
        super().__init__(
            f"Failed to connect to MCP server '{server_name}': {reason}",
            server_name=server_name,
            status_code=503,  # 503 Service Unavailable
        )


class ServerNotFoundError(ServerError):
    """
    Raised when requesting an MCP server that doesn't exist in our registry.
    """

    def __init__(self, server_name: str) -> None:
        super().__init__(
            f"MCP server '{server_name}' not found in registry",
            server_name=server_name,
            status_code=404,  # 404 Not Found
        )


class ServerTimeoutError(ServerError):
    """
    Raised when a connection to an MCP server times out.
    """

    def __init__(self, server_name: str, timeout_seconds: float = 30.0) -> None:
        super().__init__(
            f"Connection to MCP server '{server_name}' timed out after {timeout_seconds}s",
            server_name=server_name,
            status_code=504,  # 504 Gateway Timeout
        )


# =============================================================================
# CLIENT ERRORS
# When the MCP client itself has issues.
# =============================================================================

class ClientError(MCPNexusError):
    """
    Raised when the MCP client encounters an error.

    Examples:
        - Client not initialized
        - Session expired
        - Protocol version mismatch
    """

    def __init__(self, message: str, **kwargs: Any) -> None:
        super().__init__(message, status_code=500, **kwargs)


# =============================================================================
# TOOL ERRORS
# When tool discovery or execution fails.
# =============================================================================

class ToolError(MCPNexusError):
    """Base exception for MCP tool-related errors."""

    def __init__(self, message: str, **kwargs: Any) -> None:
        super().__init__(message, **kwargs)


class ToolNotFoundError(ToolError):
    """
    Raised when requesting a tool that doesn't exist on the server.

    WHY a specific exception?
    The UI can show "Tool not found" vs "Tool execution failed"
    with different styling and suggested actions.
    """

    def __init__(self, tool_name: str, server_name: str = "") -> None:
        super().__init__(
            f"Tool '{tool_name}' not found on server '{server_name}'",
            details={"tool_name": tool_name, "server_name": server_name},
            status_code=404,
        )


class ToolExecutionError(ToolError):
    """
    Raised when a tool exists but fails during execution.

    This carries the tool name, arguments, and the original error
    for comprehensive debugging.
    """

    def __init__(
        self,
        tool_name: str,
        reason: str = "",
        arguments: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            f"Tool '{tool_name}' execution failed: {reason}",
            details={
                "tool_name": tool_name,
                "arguments": arguments or {},
                "reason": reason,
            },
            status_code=422,  # 422 Unprocessable Entity
        )


# =============================================================================
# RESOURCE ERRORS
# =============================================================================

class ResourceError(MCPNexusError):
    """Base exception for MCP resource-related errors."""

    def __init__(self, message: str, **kwargs: Any) -> None:
        super().__init__(message, **kwargs)


class ResourceNotFoundError(ResourceError):
    """Raised when requesting a resource that doesn't exist on the server."""

    def __init__(self, resource_uri: str, server_name: str = "") -> None:
        super().__init__(
            f"Resource '{resource_uri}' not found on server '{server_name}'",
            details={"resource_uri": resource_uri, "server_name": server_name},
            status_code=404,
        )


# =============================================================================
# PROMPT ERRORS
# =============================================================================

class PromptError(MCPNexusError):
    """Base exception for MCP prompt-related errors."""

    def __init__(self, message: str, **kwargs: Any) -> None:
        super().__init__(message, **kwargs)


class PromptNotFoundError(PromptError):
    """Raised when requesting a prompt that doesn't exist on the server."""

    def __init__(self, prompt_name: str, server_name: str = "") -> None:
        super().__init__(
            f"Prompt '{prompt_name}' not found on server '{server_name}'",
            details={"prompt_name": prompt_name, "server_name": server_name},
            status_code=404,
        )


# =============================================================================
# JSON-RPC ERRORS
# =============================================================================
# These mirror the standard JSON-RPC 2.0 error codes defined in the spec.
# WHY mirror them?
# MCP uses JSON-RPC 2.0 as its wire protocol. When the MCP SDK raises
# an RPC error, we want to wrap it in our own hierarchy so our error
# handlers can process it uniformly.
# =============================================================================

class RPCError(MCPNexusError):
    """
    Raised for JSON-RPC 2.0 protocol-level errors.

    Standard JSON-RPC error codes:
        -32700  Parse error        Invalid JSON
        -32600  Invalid Request    Not a valid JSON-RPC request
        -32601  Method not found   Method doesn't exist
        -32602  Invalid params     Invalid method parameters
        -32603  Internal error     Internal JSON-RPC error
    """

    def __init__(
        self,
        message: str,
        *,
        rpc_code: int = -32603,
        rpc_data: Any = None,
    ) -> None:
        super().__init__(
            message,
            details={"rpc_code": rpc_code, "rpc_data": rpc_data},
            status_code=500,
        )
        self.rpc_code = rpc_code
        self.rpc_data = rpc_data
