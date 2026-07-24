# ============================================================================= 
# MCP NEXUS - Centralized Configuration
# =============================================================================
#
# PURPOSE:
# --------
# This file is the SINGLE SOURCE OF TRUTH for all application configuration.
# Every module reads its settings from here — never from environment variables
# directly, never from hardcoded values.
#
# WHY Pydantic Settings?
# ----------------------
# Pydantic Settings (pydantic-settings package) provides:
#   1. Type-safe configuration — if BACKEND_PORT should be int, it validates
#   2. Environment variable loading — reads from .env files and OS env vars
#   3. Default values — sensible defaults for development
#   4. Immutability — settings can't be accidentally modified at runtime
#   5. Documentation — field descriptions serve as self-documenting config
#
# WHY NOT os.environ directly?
# ----------------------------
# Using os.environ["MY_VAR"] is fragile:
#   - No type checking (everything is a string)
#   - No validation (empty string? missing key? typo?)
#   - No defaults (crashes if var is missing)
#   - Scattered across codebase (which module reads which var?)
# Pydantic Settings solves ALL of these problems.
#
# REAL-WORLD ANALOGY:
# -------------------
# Think of this file as a car's dashboard. Instead of checking individual
# sensors (tire pressure, fuel, speed) scattered around the car, you have
# ONE centralized dashboard that displays everything in a unified format.
#
# HOW IT WORKS:
# 1. Pydantic reads .env file (via python-dotenv) at startup
# 2. Environment variables OVERRIDE .env values (for production)
# 3. Default values are used if neither exists
# 4. Values are validated and type-coerced automatically
#
# INTERVIEW QUESTION:
# "How do you manage configuration in a production Python application?"
# Answer: Use Pydantic Settings for type-safe configuration that reads from
# environment variables with validation, defaults, and .env file support.
# In production (Kubernetes, AWS), env vars are injected by the platform.
# In development, .env files provide local overrides.
#
# DESIGN PATTERN: Singleton
# Only ONE instance of Settings should exist per application lifecycle.
# We achieve this with @lru_cache (see get_settings() at the bottom).
# =============================================================================

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


# ---------------------------------------------------------------------------
# WHY use Path for BASE_DIR?
# pathlib.Path is the modern Python way to handle file paths.
# It's OS-agnostic (works on Windows, Mac, Linux without string manipulation)
# and provides intuitive path operations (/ operator for joining).
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent.parent  # → MCP_PROJECT/


class Settings(BaseSettings):
    """
    Application-wide configuration.

    WHY a class instead of a dictionary?
    - Classes provide type checking (IDE autocomplete, mypy validation)
    - Pydantic validates values at instantiation time, not at access time
    - Inheritance allows environment-specific overrides (TestSettings, etc.)

    HOW environment variables map to fields:
    Field `app_name` → Environment variable `APP_NAME`
    Field `backend_port` → Environment variable `BACKEND_PORT`
    (Pydantic converts field names to UPPER_SNAKE_CASE automatically)
    """

    # --- Application Metadata ---
    # These identify the application in logs, monitoring, and API docs.
    app_name: str = "MCP Nexus"
    app_env: str = "development"  # development | staging | production
    debug: bool = True
    log_level: str = "DEBUG"  # DEBUG | INFO | WARNING | ERROR | CRITICAL

    # --- FastAPI Backend ---
    # WHY 127.0.0.1 instead of 0.0.0.0?
    # 127.0.0.1 only accepts connections from the local machine (secure).
    # 0.0.0.0 accepts connections from ANY machine (needed in Docker/production).
    # For local development, 127.0.0.1 is the safe default.
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000

    # --- Streamlit Frontend ---
    frontend_port: int = 8501

    # --- LLM Configuration (Multi-Provider) ---
    # WHY support multiple LLM providers?
    # In production, teams often switch between LLMs based on cost, latency,
    # and capability. Having a pluggable provider system demonstrates the
    # Strategy Pattern — the application logic doesn't change when you
    # swap from Gemini to Grok to OpenAI.
    llm_provider: str = "groq"  # gemini | openai | grok | groq
    gemini_api_key: str = ""
    openai_api_key: str = ""
    grok_api_key: str = ""
    grok_base_url: str = "https://api.x.ai/v1"
    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"

    # --- Ollama (Local Fallback) ---
    # WHY Ollama?
    # Cloud LLM APIs (Gemini, Groq, OpenAI) can return 503 errors during
    # high demand. Ollama runs locally and is always available.
    # It exposes an OpenAI-compatible API at /v1, so we can use the same
    # AsyncOpenAI client — zero extra dependencies.
    ollama_base_url: str = "http://127.0.0.1:11434/v1"
    ollama_model: str = "llama3.2"
    llm_fallback_enabled: bool = True

    # --- Database ---
    # WHY SQLite?
    # Zero configuration. No server to install. File-based.
    # Perfect for a demo/portfolio project. In production, you'd swap
    # this for PostgreSQL — but the service layer abstraction makes
    # that swap trivial (that's the power of good architecture).
    db_path: str = str(BASE_DIR / "data" / "mcp_nexus.db")

    # --- MCP Server Configuration ---
    # These define where our demo MCP servers listen.
    # WHY different ports?
    # Each MCP server runs as an independent process (like microservices).
    # Separate ports prevent conflicts and enable independent scaling.
    # WHY 5 servers?
    # Each server represents a different industry vertical:
    # Math=FinTech, Weather=Logistics, Database=Analytics,
    # DevOps=Cloud/SRE, NLP=AI/Content
    finance_server_port: int = 8010
    weather_server_port: int = 8011
    database_server_port: int = 8012
    devops_server_port: int = 8013
    nlp_server_port: int = 8014
    github_server_port: int = 8015
    filesystem_server_port: int = 8016
    web_search_server_port: int = 8017

    # --- Pydantic Settings Configuration ---
    # WHY model_config instead of class Config?
    # Pydantic V2 replaced the inner class Config with model_config dict.
    # This is more explicit and avoids naming conflicts.
    model_config = SettingsConfigDict(
        # WHERE to look for the .env file
        env_file=str(BASE_DIR / ".env"),
        # Whether env file values are overridden by system env vars
        # True = system env vars win (correct for production)
        env_file_encoding="utf-8",
        # Allow extra fields without raising validation errors
        # WHY? In production, there may be env vars we don't use.
        extra="ignore",
    )

    @property
    def backend_url(self) -> str:
        """Computed property: Full URL for the FastAPI backend."""
        return f"http://{self.backend_host}:{self.backend_port}"

    @property
    def is_development(self) -> bool:
        """Check if we're running in development mode."""
        return self.app_env == "development"


# =============================================================================
# SINGLETON PATTERN via @lru_cache
# =============================================================================
# WHY @lru_cache?
# Settings should be loaded ONCE and reused everywhere. Creating a new
# Settings() instance each time would:
#   1. Re-read the .env file (I/O overhead)
#   2. Re-validate all fields (CPU overhead)
#   3. Potentially get different values if env vars changed mid-execution
#
# @lru_cache(maxsize=1) ensures the function returns the SAME instance
# every time it's called — effectively making it a Singleton.
#
# WHY NOT a global variable?
# Global variables are initialized at import time, which makes testing
# difficult (you can't inject different settings for tests).
# A cached function allows us to clear the cache in tests:
#   get_settings.cache_clear()
#
# INTERVIEW QUESTION:
# "What is the Singleton pattern and when should you use it?"
# Answer: Singleton ensures a class has only one instance. Use it for
# shared resources like configuration, database connections, or loggers.
# In Python, @lru_cache on a factory function is more Pythonic than
# implementing __new__ or using metaclasses.
# =============================================================================
@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """
    Get the application settings singleton.

    Returns the same Settings instance on every call.
    Call get_settings.cache_clear() to reset (useful in tests).
    """
    import dotenv
    dotenv.load_dotenv(str(BASE_DIR / ".env"), override=True)
    return Settings()
