# =============================================================================
# MCP NEXUS — Structured Logging Configuration
# =============================================================================
#
# PURPOSE:
# --------
# Configure a production-grade logging system that outputs structured,
# readable logs for both development (console) and production (files).
#
# WHY STRUCTURED LOGGING?
# -----------------------
# Unstructured logs:  "Error occurred in tool execution"
# Structured logs:    {"level": "ERROR", "module": "tool_service",
#                      "tool": "add", "error": "division by zero",
#                      "timestamp": "2025-01-15T10:30:00Z"}
#
# Structured logs can be searched, filtered, and aggregated by tools
# like Elasticsearch, Datadog, or CloudWatch. Unstructured logs cannot.
#
# WHY Rich?
# ---------
# The `rich` library provides beautiful, color-coded console output.
# In development, this makes logs DRAMATICALLY easier to read.
# In production, you'd switch to JSON-formatted logs for machine parsing.
#
# HOW COMPANIES DO THIS:
# ----------------------
# - Google: Uses structured logging with Cloud Logging (JSON format)
# - AWS: CloudWatch Logs with structured JSON
# - Anthropic: Python stdlib logging with custom formatters
# We follow the Python stdlib approach with Rich for development beauty.
#
# DESIGN PATTERN: Configuration Pattern
# Logging is configured ONCE at application startup, then used everywhere
# via logging.getLogger(__name__). This is Python's built-in DI for logging.
#
# INTERVIEW QUESTION:
# "Why use logging.getLogger(__name__) instead of print()?"
# Answer:
#   1. Log levels: DEBUG, INFO, WARNING, ERROR, CRITICAL (print has none)
#   2. Routing: Logs can go to console, files, or external services
#   3. Filtering: You can silence noisy modules without changing their code
#   4. Context: __name__ automatically includes the module path
#   5. Thread-safe: logging module handles concurrent access; print doesn't
# =============================================================================

import logging
import sys
from pathlib import Path

from rich.console import Console
from rich.logging import RichHandler

from app.core.config import get_settings


def setup_logging() -> None:
    """
    Configure the application-wide logging system.

    This function should be called ONCE at application startup (in main.py).
    After this, any module can use:
        import logging
        logger = logging.getLogger(__name__)
        logger.info("Something happened")

    HOW IT WORKS:
    1. Gets the log level from configuration (Settings)
    2. Creates a Rich console handler for beautiful terminal output
    3. Creates a file handler for persistent log storage
    4. Attaches both handlers to the root logger
    5. Suppresses noisy third-party loggers (uvicorn, httpx)
    """
    settings = get_settings()

    # ---------------------------------------------------------------------------
    # WHY convert string to logging constant?
    # Settings stores log_level as a string ("DEBUG", "INFO", etc.)
    # but Python's logging module uses integer constants.
    # getattr safely converts: "DEBUG" → logging.DEBUG (10)
    # ---------------------------------------------------------------------------
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)

    # ---------------------------------------------------------------------------
    # HANDLER 1: Rich Console Handler (Development)
    # WHY RichHandler?
    # It provides color-coded, beautifully formatted console output with:
    #   - Syntax-highlighted tracebacks
    #   - Clickable file paths in modern terminals
    #   - Timestamp formatting
    #   - Module name display
    # This makes debugging 10x faster during development.
    # ---------------------------------------------------------------------------
    console = Console(stderr=True)  # WHY stderr? Keeps stdout clean for data output
    rich_handler = RichHandler(
        console=console,
        show_time=True,
        show_path=True,        # Show file path where log was generated
        rich_tracebacks=True,  # Beautiful, syntax-highlighted tracebacks
        tracebacks_show_locals=settings.debug,  # Show local variables only in debug
        markup=True,           # Allow Rich markup in log messages
    )
    rich_handler.setLevel(log_level)

    # ---------------------------------------------------------------------------
    # HANDLER 2: File Handler (Persistence)
    # WHY both console AND file?
    # Console logs disappear when the terminal closes. File logs persist.
    # In production, file logs are shipped to centralized logging services.
    # For our project, file logs enable the Logs page in the UI to display
    # historical log entries.
    # ---------------------------------------------------------------------------
    log_dir = Path(settings.db_path).parent  # Same directory as the database
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "mcp_nexus.log"

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(log_level)

    # WHY this format?
    # ISO timestamp + level + module + message is the industry standard.
    # The module name (__name__) tells you EXACTLY which file generated
    # the log — essential when debugging across 50+ files.
    file_formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    file_handler.setFormatter(file_formatter)

    # ---------------------------------------------------------------------------
    # ROOT LOGGER CONFIGURATION
    # WHY configure the root logger?
    # All loggers in Python inherit from the root logger.
    # By configuring it here, every module's logger automatically
    # gets our handlers and formatting — zero additional setup needed.
    # ---------------------------------------------------------------------------
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    # Remove any existing handlers (prevents duplicate logs on re-init)
    root_logger.handlers.clear()

    root_logger.addHandler(rich_handler)
    root_logger.addHandler(file_handler)

    # ---------------------------------------------------------------------------
    # SUPPRESS NOISY THIRD-PARTY LOGGERS
    # WHY?
    # Libraries like uvicorn, httpx, and asyncio emit TONS of DEBUG logs
    # that drown out our application logs. We silence them to WARNING level
    # so they only show up when something's actually wrong.
    #
    # BEST PRACTICE: Always suppress third-party loggers explicitly.
    # Failing to do so is one of the most common "noisy logs" complaints
    # in production Python applications.
    # ---------------------------------------------------------------------------
    noisy_loggers = [
        "uvicorn",
        "uvicorn.access",
        "uvicorn.error",
        "httpx",
        "httpcore",
        "asyncio",
        "watchfiles",
        "multipart",
    ]
    for logger_name in noisy_loggers:
        logging.getLogger(logger_name).setLevel(logging.WARNING)

    # Log the startup configuration
    app_logger = logging.getLogger("app")
    app_logger.info(
        "Logging initialized — level=%s, env=%s, log_file=%s",
        settings.log_level,
        settings.app_env,
        log_file,
    )
