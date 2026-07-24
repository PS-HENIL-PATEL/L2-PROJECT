# =============================================================================
# MCP NEXUS — Dependency Injection (DI) Providers
# =============================================================================
#
# PURPOSE:
# --------
# Centralizes all dependency providers for FastAPI routes.
#
# DESIGN PATTERN: DEPENDENCY INJECTION (DI)
# -----------------------------------------
# DI is a technique where an object receives its dependencies from outside
# rather than creating them itself.
#
# Example without DI (Bad):
#   def my_route():
#       settings = Settings() # Hardcoded dependency
#       return settings.app_name
#
# Example with DI (Good):
#   def my_route(settings: Settings = Depends(get_settings)):
#       return settings.app_name
#
# WHY USE DI?
# 1. Testability: In tests, we can easily swap `get_settings` with a mock
#    provider that returns test configurations without changing the route code.
# 2. Reusability: Providers like database sessions can be reused across routes.
# 3. Request Lifecycle: FastAPI automatically handles cleanup (like closing
#    DB connections) if the provider uses a `yield` statement.
#
# HOW FASTAPI DOES IT:
# --------------------
# FastAPI uses the `Depends` keyword in route signatures. Before running the
# route, FastAPI calls the provider function, resolves the dependency, and
# injects it into the route handler.
# =============================================================================

import logging
from functools import lru_cache

from app.core.config import Settings, get_settings
from app.core.event_bus import EventBus
from app.mcp_client.client_manager import ClientManager
from app.services.server_service import ServerService
from app.services.tool_service import ToolService
from app.services.resource_service import ResourceService
from app.services.prompt_service import PromptService
from app.logging.rpc_logger import RPCLogger

logger = logging.getLogger(__name__)


def get_app_settings() -> Settings:
    """
    Provide the application configuration.
    
    This just wraps the global `get_settings` function so it can be
    used cleanly in FastAPI `Depends()`.
    """
    return get_settings()


@lru_cache()
def get_event_bus() -> EventBus:
    """
    Provide a singleton instance of the EventBus.
    
    WHY @lru_cache?
    Same as the settings — we only want ONE event bus for the entire
    application so that publishers and subscribers are talking to the
    same central hub.
    """
    logger.debug("Creating EventBus singleton")
    return EventBus()


@lru_cache()
def get_rpc_logger() -> RPCLogger:
    """
    Provide a singleton instance of the RPCLogger.
    Depends on EventBus.
    """
    logger.debug("Creating RPCLogger singleton")
    event_bus = get_event_bus()
    return RPCLogger(event_bus=event_bus)


@lru_cache()
def get_client_manager() -> ClientManager:
    """
    Provide a singleton instance of the ClientManager.
    Depends on EventBus.
    """
    logger.debug("Creating ClientManager singleton")
    event_bus = get_event_bus()
    return ClientManager(event_bus=event_bus)


def get_server_service() -> ServerService:
    """
    Provide a new instance of ServerService per request.
    
    WHY NOT singleton?
    Services generally shouldn't hold state. They orchestrate actions
    using stateful singletons (like ClientManager) and config.
    """
    manager = get_client_manager()
    settings = get_settings()
    return ServerService(client_manager=manager, settings=settings)


def get_tool_service() -> ToolService:
    manager = get_client_manager()
    return ToolService(client_manager=manager)


def get_resource_service() -> ResourceService:
    manager = get_client_manager()
    return ResourceService(client_manager=manager)


def get_prompt_service() -> PromptService:
    manager = get_client_manager()
    return PromptService(client_manager=manager)
