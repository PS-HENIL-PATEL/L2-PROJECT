# =============================================================================
# MCP NEXUS — FastAPI Middleware
# =============================================================================
#
# PURPOSE:
# --------
# Middleware intercepts EVERY HTTP request and response flowing through
# FastAPI. It's the "security checkpoint" and "observer" of our API.
#
# REAL-WORLD ANALOGY:
# -------------------
# Middleware is like airport security: every passenger (request) goes through
# it before reaching their gate (route handler), and every passenger
# (response) passes through it again on the way out.
#
# WHAT OUR MIDDLEWARE DOES:
# 1. CORS — Allows the Streamlit frontend to call the FastAPI backend
# 2. Request Logging — Logs every incoming request and outgoing response
# 3. Error Handling — Catches unhandled exceptions and returns clean JSON
#
# WHY CORS?
# ---------
# CORS (Cross-Origin Resource Sharing) is a browser security feature.
# When Streamlit (http://localhost:8501) calls FastAPI (http://localhost:8000),
# the browser blocks it because they're different "origins" (different ports).
# CORS middleware tells the browser: "It's OK, I trust localhost:8501."
#
# WHY NOT put error handling in each route?
# Having try/except in every route handler is:
#   1. Repetitive (violates DRY)
#   2. Error-prone (forget one handler → unhandled exception → crash)
#   3. Inconsistent (different handlers might format errors differently)
# Middleware catches EVERYTHING in ONE place.
#
# INTERVIEW QUESTION:
# "What is middleware and how does it differ from a route handler?"
# Answer: Middleware wraps ALL routes. It runs BEFORE and AFTER every request.
# Route handlers only run for matching URLs. Middleware handles cross-cutting
# concerns (logging, auth, CORS, error handling) that apply universally.
#
# DESIGN PATTERN: Chain of Responsibility / Decorator Pattern
# Each middleware wraps the next one, forming a pipeline:
# Request → CORS → Logging → Error Handler → Route Handler → Response
# =============================================================================

import logging
import time
from typing import Callable

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.exceptions import MCPNexusError

logger = logging.getLogger(__name__)

# Lazy import to avoid circular imports at module load time
def _get_collector():
    """Lazy-load the ObservabilityCollector to avoid circular import issues."""
    try:
        from app.observability.collector import get_collector
        return get_collector()
    except Exception:
        return None


def setup_middleware(app: FastAPI) -> None:
    """
    Configure all middleware for the FastAPI application.

    This function is called once during app initialization (in main.py).
    Middleware is applied in REVERSE order — the last one added is the
    first one to process the request.

    Args:
        app: The FastAPI application instance.
    """

    # =========================================================================
    # MIDDLEWARE 1: CORS (Cross-Origin Resource Sharing)
    # =========================================================================
    # WHY these specific settings?
    # - allow_origins: Only trust our Streamlit frontend
    # - allow_methods: We only need GET, POST, DELETE (not PUT, PATCH)
    # - allow_headers: Accept standard headers plus our custom ones
    #
    # SECURITY NOTE:
    # In production, NEVER use allow_origins=["*"].
    # That allows ANY website to call your API, enabling CSRF attacks.
    # Always whitelist specific origins.
    # For development, we allow localhost on common ports.
    # =========================================================================
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:8501",    # Streamlit default port
            "http://127.0.0.1:8501",
            "http://localhost:3000",     # React (if ever needed)
            "http://127.0.0.1:3000",
        ],
        allow_credentials=True,        # Allow cookies (for future auth)
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["*"],           # Accept all headers (safe because origins are whitelisted)
    )

    # =========================================================================
    # MIDDLEWARE 2: Request Logging
    # =========================================================================
    # Logs every request with method, path, status code, and duration.
    # This is essential for debugging and monitoring.
    #
    # WHY use @app.middleware("http") instead of a class?
    # FastAPI supports both styles. The decorator style is more concise
    # for simple middleware. Class-based middleware (BaseHTTPMiddleware)
    # is better for complex middleware with state.
    # =========================================================================
    @app.middleware("http")
    async def log_requests(request: Request, call_next: Callable) -> Response:
        """
        Log every HTTP request and response.

        This middleware:
        1. Records the start time
        2. Passes the request to the next middleware/handler
        3. Records the end time
        4. Logs the request details and response status
        5. Adds custom headers for debugging

        WHY measure duration here?
        Middleware-level timing captures the TOTAL request time,
        including all route handler logic, database queries, and
        MCP server calls. This is the most accurate measurement.
        """
        start_time = time.perf_counter()

        # Extract request info for logging
        method = request.method
        path = request.url.path
        client_host = request.client.host if request.client else "unknown"

        # Process the request through the remaining middleware and route handler
        exc_captured = None
        try:
            response = await call_next(request)
        except Exception as exc:
            # If an unhandled exception escapes the route handler,
            # log it and return a clean error response.
            logger.exception("Unhandled exception in %s %s", method, path)
            exc_captured = exc
            response = JSONResponse(
                status_code=500,
                content={
                    "error": {
                        "type": "InternalServerError",
                        "message": "An unexpected error occurred",
                    }
                },
            )

        # Calculate request duration
        duration_ms = (time.perf_counter() - start_time) * 1000

        # Add debugging headers to the response
        # WHY custom headers?
        # They're useful for debugging without reading logs:
        # curl -v http://localhost:8000/health shows these in the response.
        response.headers["X-Request-Duration-Ms"] = f"{duration_ms:.2f}"
        response.headers["X-Powered-By"] = "MCP Nexus"

        # Log the request (color-coded by status for Rich logger)
        status_code = response.status_code
        log_message = (
            f"{method} {path} → {status_code} "
            f"({duration_ms:.1f}ms) "
            f"[client: {client_host}]"
        )

        if status_code >= 500:
            logger.error(log_message)
        elif status_code >= 400:
            logger.warning(log_message)
        else:
            logger.info(log_message)

        # ── OBSERVABILITY: Record this request's metrics ──────────────────
        # Skip observability/static paths to avoid noise in the dashboard.
        _skip_paths = ("/api/v1/observability", "/favicon", "/__pycache__")
        if not any(path.startswith(p) for p in _skip_paths):
            try:
                collector = _get_collector()
                if collector:
                    collector.record_http_request(
                        method=method,
                        path=path,
                        status_code=status_code,
                        duration_ms=duration_ms,
                        client_host=client_host,
                    )
                    # Also record to error tracker if an exception was thrown
                    if exc_captured is not None:
                        collector.record_error(exc_captured, context={"path": path, "method": method})
            except Exception as obs_exc:
                logger.debug("Observability middleware error (non-fatal): %s", obs_exc)
        # ─────────────────────────────────────────────────────────────────

        return response

    # =========================================================================
    # MIDDLEWARE 3: Application Error Handler
    # =========================================================================
    # Catches our custom MCPNexusError exceptions and converts them to
    # proper JSON responses with appropriate HTTP status codes.
    #
    # WHY an exception handler instead of try/except in routes?
    # 1. DRY — one handler for all routes
    # 2. Consistent error format across the entire API
    # 3. Route handlers stay clean (no error formatting logic)
    # =========================================================================
    @app.exception_handler(MCPNexusError)
    async def mcp_nexus_error_handler(request: Request, exc: MCPNexusError) -> JSONResponse:
        """
        Handle all MCPNexusError exceptions uniformly.

        This converts our custom exceptions (ToolNotFoundError,
        ServerConnectionError, etc.) into clean JSON responses
        with the correct HTTP status code.

        Example response:
        {
            "error": {
                "type": "ToolNotFoundError",
                "message": "Tool 'add' not found on server 'math'",
                "details": {"tool_name": "add", "server_name": "math"}
            }
        }
        """
        logger.warning(
            "Application error: %s — %s (status=%d)",
            exc.__class__.__name__,
            exc.message,
            exc.status_code,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_dict(),
        )
