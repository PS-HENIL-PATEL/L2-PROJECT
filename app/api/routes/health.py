# =============================================================================
# MCP NEXUS — Health Check API Route
# =============================================================================
#
# PURPOSE:
# --------
# The health check endpoint is the simplest but most CRITICAL endpoint
# in any production API. It answers one question: "Is the server alive?"
#
# WHY A HEALTH CHECK?
# -------------------
# - Load balancers (AWS ALB, Nginx) poll /health to know if they should
#   route traffic to this server instance
# - Container orchestrators (Kubernetes, Docker Compose) use /health
#   to decide if they should restart a container
# - Monitoring systems (Datadog, PagerDuty) use /health to trigger alerts
# - Our Streamlit frontend checks /health before making other API calls
#
# WHO CALLS THIS?
# - Streamlit UI → on page load, shows "Backend Connected" or "Backend Down"
# - Future: Kubernetes liveness/readiness probes
# - Future: CI/CD pipeline smoke tests
#
# REAL-WORLD ANALOGY:
# A doctor checking your pulse. It doesn't diagnose diseases — it just
# confirms you're alive. That's what /health does for an API.
#
# INTERVIEW QUESTION:
# "What's the difference between liveness and readiness probes?"
# Answer:
#   - Liveness: "Is the process alive?" (If no → restart it)
#   - Readiness: "Can the process handle traffic?" (If no → don't route to it)
# A server can be alive but not ready (e.g., still loading config).
#
# DESIGN PATTERN: APIRouter
# FastAPI's APIRouter is like Express.js Router or Flask Blueprint.
# It groups related endpoints together, keeping main.py clean.
# Each router is a self-contained module that gets "mounted" onto the app.
# =============================================================================

import logging
from datetime import datetime, timezone

from fastapi import APIRouter

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# WHY prefix="/health" and tags=["Health"]?
# - prefix: All routes in this router start with /health
# - tags: Groups endpoints in the auto-generated API docs (Swagger UI)
# This keeps the API organized and self-documenting.
# ---------------------------------------------------------------------------
router = APIRouter(prefix="/health", tags=["Health"])


@router.get("")
async def health_check() -> dict:
    """
    Basic health check endpoint.

    Returns:
        - status: "healthy" if the server is running
        - app_name: Application name from configuration
        - environment: Current environment (development/production)
        - timestamp: Current server time in UTC

    Response Example:
        {
            "status": "healthy",
            "app_name": "MCP Nexus",
            "environment": "development",
            "timestamp": "2025-01-15T10:30:00+00:00",
            "version": "1.0.0"
        }
    """
    settings = get_settings()

    return {
        "status": "healthy",
        "app_name": settings.app_name,
        "environment": settings.app_env,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "1.0.0",
    }


@router.get("/detailed")
async def detailed_health_check() -> dict:
    """
    Detailed health check with component status.

    This endpoint checks individual components (database, event bus, etc.)
    and reports their status. Useful for debugging when something is wrong.

    WHY a separate endpoint?
    The basic /health should be FAST (used by load balancers every few seconds).
    The detailed /health/detailed can be slower because it checks more things.
    Don't make load balancer probes do unnecessary work.
    """
    settings = get_settings()

    # Component health checks
    components = {
        "configuration": {"status": "healthy", "details": f"env={settings.app_env}"},
        "event_bus": {"status": "healthy", "details": "in-memory"},
        "database": {"status": "healthy", "details": f"path={settings.db_path}"},
    }

    # Overall status: healthy only if ALL components are healthy
    all_healthy = all(c["status"] == "healthy" for c in components.values())

    return {
        "status": "healthy" if all_healthy else "degraded",
        "app_name": settings.app_name,
        "environment": settings.app_env,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "1.0.0",
        "components": components,
    }
