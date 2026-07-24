# =============================================================================
# MCP NEXUS — Pytest Shared Fixtures
# =============================================================================
#
# PURPOSE:
# --------
# conftest.py is a special pytest file. Fixtures defined here are
# automatically available to ALL test files in this directory and below.
# No imports needed — pytest discovers and injects them automatically.
#
# WHY conftest.py?
# ----------------
# Without conftest.py, every test file would need to create its own
# test client, mock settings, and event bus. That's repetitive and
# error-prone. conftest.py centralizes shared test setup.
#
# WHAT ARE FIXTURES?
# -----------------
# A fixture is a function that provides test data or test infrastructure.
# Think of it as "test setup" that pytest calls before each test.
#
# Example:
#   @pytest.fixture
#   def client():
#       return TestClient(app)
#
#   def test_health(client):  # pytest auto-injects 'client' fixture
#       response = client.get("/api/v1/health")
#       assert response.status_code == 200
# =============================================================================

import pytest
from fastapi.testclient import TestClient

from app.api.main import app
from app.core.config import Settings, get_settings
from app.core.event_bus import EventBus


@pytest.fixture
def test_settings() -> Settings:
    """
    Provide test-specific settings.

    WHY override settings in tests?
    Tests should be isolated and predictable. Using the real .env file
    would make tests depend on the developer's environment, breaking
    on other machines. Test settings use hardcoded, known values.
    """
    return Settings(
        app_name="MCP Nexus Test",
        app_env="testing",
        debug=True,
        log_level="WARNING",  # Suppress noisy logs during tests
    )


@pytest.fixture
def test_event_bus() -> EventBus:
    """
    Provide a fresh EventBus for each test.

    WHY a fresh instance?
    Tests should be independent. If Test A emits events, Test B
    shouldn't see them. A fresh EventBus per test ensures isolation.
    """
    return EventBus()


@pytest.fixture
def client(test_settings: Settings) -> TestClient:
    """
    Provide a FastAPI TestClient for API testing.

    WHY TestClient instead of httpx?
    TestClient (from Starlette) runs the app in-process — no server needed.
    This makes tests fast and deterministic (no port conflicts, no network).

    The dependency_overrides inject our test settings instead of
    reading from .env, ensuring test isolation.
    """
    # Override the settings dependency with test settings
    app.dependency_overrides[get_settings] = lambda: test_settings

    with TestClient(app) as test_client:
        yield test_client

    # Clean up overrides after tests
    app.dependency_overrides.clear()
