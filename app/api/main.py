# =============================================================================
# MCP NEXUS — FastAPI Application Entry Point
# =============================================================================
#
# PURPOSE:
# --------
# This is the MAIN entry point for the FastAPI backend.
# It initializes the application, configures middleware, registers routes,
# and manages the application lifecycle.
#
# REAL-WORLD ANALOGY:
# -------------------
# This file is like the "main office" of a company. It:
# 1. Opens the doors (starts the server)
# 2. Hires the receptionist (registers middleware)
# 3. Sets up departments (registers route modules)
# 4. Coordinates shutdown (cleans up resources)
#
# HOW FastAPI WORKS:
# -----------------
# FastAPI is built on Starlette (ASGI framework) and Pydantic.
# ASGI (Asynchronous Server Gateway Interface) is the async successor to WSGI.
#
# Request lifecycle:
#   Client → Uvicorn (ASGI server) → FastAPI → Middleware → Route Handler
#   Client ← Uvicorn ← FastAPI ← Middleware ← Route Handler
#
# WHY FastAPI over Flask?
# See the comparison table in the implementation plan. Key points:
# 1. Native async (no monkey-patching like gevent)
# 2. Automatic OpenAPI docs (try /docs after starting the server!)
# 3. Pydantic integration (same validation library MCP uses)
# 4. Type-safe routing (IDE autocomplete for request/response models)
#
# WHAT IS THE LIFESPAN?
# --------------------
# FastAPI's lifespan is a context manager that runs:
# - BEFORE the first request (startup): Initialize resources
# - AFTER the last request (shutdown): Clean up resources
#
# WHY lifespan instead of @app.on_event?
# @app.on_event("startup") is DEPRECATED in FastAPI.
# lifespan is the modern replacement and provides:
# 1. Better resource management (context manager = guaranteed cleanup)
# 2. Ability to share state between startup and shutdown
# 3. Proper typing support
#
# INTERVIEW QUESTION:
# "What is ASGI and how does it differ from WSGI?"
# Answer: WSGI (Web Server Gateway Interface) is synchronous — each
# request blocks a worker thread. ASGI is asynchronous — a single
# worker can handle thousands of concurrent connections using asyncio.
# FastAPI uses ASGI via Uvicorn, making it ideal for I/O-bound workloads
# like MCP server communication.
# =============================================================================

import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.api.dependencies import get_server_service, get_client_manager
from app.api.middleware import setup_middleware
from app.api.routes.health import router as health_router
from app.api.routes.servers import router as servers_router
from app.api.routes.tools import router as tools_router
from app.api.routes.resources import router as resources_router
from app.api.routes.prompts import router as prompts_router
from app.api.routes.chat import router as chat_router
from app.api.routes.inspector import router as inspector_router
from app.api.routes.observability import router as observability_router
from app.core.config import get_settings
from app.logging.logger import setup_logging

logger = logging.getLogger(__name__)


# =============================================================================
# APPLICATION LIFESPAN
# =============================================================================
# This context manager controls what happens when the app starts and stops.
# =============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifecycle manager.
    """
    # =========================================================================
    # STARTUP PHASE
    # =========================================================================
    setup_logging()

    settings = get_settings()
    logger.info("=" * 60)
    logger.info("  %s is starting up!", settings.app_name)
    logger.info("  Environment: %s", settings.app_env)
    logger.info("  Debug Mode: %s", settings.debug)
    logger.info("  Backend URL: %s", settings.backend_url)
    logger.info("  API Docs: %s/docs", settings.backend_url)
    logger.info("=" * 60)

    # Initialize Event Bus and RPC Logger eagerly so they capture startup events
    from app.api.dependencies import get_event_bus, get_rpc_logger
    get_event_bus()
    get_rpc_logger()

    # Initialize Observability Collector and attach log handler
    from app.observability.collector import get_collector
    from app.observability.log_handler import ObservabilityLogHandler
    from app.observability.system_monitor import SystemMonitor
    collector = get_collector()
    obs_log_handler = ObservabilityLogHandler(collector)
    logging.getLogger().addHandler(obs_log_handler)
    logger.info("Observability collector initialized and log handler attached")

    # Start system resource monitor as a background task
    system_monitor = SystemMonitor(collector)
    monitor_task = asyncio.create_task(system_monitor.run())
    logger.info("SystemMonitor background task started")

    # Initialize MCP Client Manager and connect to demo servers
    logger.info("Initializing MCP Client connections...")
    server_service = get_server_service()
    
    # We attempt to connect in the background so app startup isn't blocked
    # if a server is slow or down.
    asyncio.create_task(server_service.connect_all_default_servers())

    # =========================================================================
    # YIELD — Application is now running and accepting requests.
    # =========================================================================
    yield

    # =========================================================================
    # SHUTDOWN PHASE
    # =========================================================================
    logger.info("=" * 60)
    logger.info("  %s is shutting down...", settings.app_name)
    
    # Stop system monitor
    try:
        system_monitor.stop()
        monitor_task.cancel()
    except Exception:
        pass

    # Disconnect all MCP clients cleanly
    client_manager = get_client_manager()
    await client_manager.disconnect_all()
    
    logger.info("  Goodbye! 👋")
    logger.info("=" * 60)


# =============================================================================
# FASTAPI APPLICATION INSTANCE
# =============================================================================

app = FastAPI(
    title="MCP Nexus API",
    description=(
        "Backend API for the MCP Nexus platform. "
        "Provides endpoints for managing MCP server connections, "
        "discovering and executing tools, reading resources, "
        "rendering prompts, and inspecting JSON-RPC communication."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",       # Swagger UI at /docs
    redoc_url="/redoc",     # ReDoc at /redoc
    openapi_url="/openapi.json",  # Raw OpenAPI schema
)


# =============================================================================
# SETUP MIDDLEWARE
# =============================================================================
setup_middleware(app)


# =============================================================================
# REGISTER ROUTE MODULES
# =============================================================================

# Phase 1: Health check
app.include_router(health_router, prefix="/api/v1")

# Phase 3: Servers
app.include_router(servers_router, prefix="/api/v1")

# Phase 4: Discovery Layer
app.include_router(tools_router, prefix="/api/v1")
app.include_router(resources_router, prefix="/api/v1")
app.include_router(prompts_router, prefix="/api/v1")

# Phase 5: JSON-RPC Inspector
from app.api.routes.inspector import router as inspector_router
app.include_router(inspector_router, prefix="/api/v1")

# Phase 8: Chat & LLM Orchestrator
from app.api.routes.chat import router as chat_router
app.include_router(chat_router, prefix="/api/v1/chat", tags=["Chat"])

# Phase 9: Observability Platform
app.include_router(observability_router, prefix="/api/v1")


from fastapi.staticfiles import StaticFiles

# =============================================================================
# SERVE FRONTEND (STATIC FILES)
# =============================================================================
from fastapi.responses import FileResponse
from fastapi import Request

@app.get("/{path:path}")
async def serve_frontend(path: str, request: Request):
    if not path or path == "":
        path = "index.html"
    file_path = os.path.join("frontend", path)
    if os.path.isfile(file_path):
        response = FileResponse(file_path)
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response
    return FileResponse(os.path.join("frontend", "index.html"))

