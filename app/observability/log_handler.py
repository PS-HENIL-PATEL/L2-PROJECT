# =============================================================================
# MCP NEXUS — Observability Log Handler
# =============================================================================
#
# PURPOSE:
# --------
# A Python logging.Handler subclass that intercepts log records from the
# standard Python logging system and feeds them into the ObservabilityCollector.
#
# This gives us a real-time, filterable log store accessible via the API
# without modifying any of the existing logging call sites.
#
# DESIGN PATTERN: Adapter
# Adapts Python's logging.LogRecord → our LogEntry model.
# =============================================================================

import logging

from app.observability.models import LogEntry


class ObservabilityLogHandler(logging.Handler):
    """
    A logging handler that feeds log records into the ObservabilityCollector.

    Attach to the root logger AFTER the collector is initialized:

        root_logger = logging.getLogger()
        root_logger.addHandler(ObservabilityLogHandler(collector))

    WHY inherit from logging.Handler?
    It's the standard Python extension point for custom log routing.
    This way, EVERY log call across the entire codebase (including
    third-party libraries) is automatically captured.
    """

    def __init__(self, collector):
        super().__init__()
        self.collector = collector
        # Only capture application-relevant levels (no DEBUG spam from libraries)
        self.setLevel(logging.INFO)

    def emit(self, record: logging.LogRecord) -> None:
        """
        Called by the logging framework for every log record that passes
        the level filter. We forward it to the collector.
        """
        try:
            # Skip our own debug messages to prevent infinite recursion
            if record.name.startswith("app.observability"):
                return

            # Format the message (applies %s interpolation)
            message = self.format(record)

            self.collector.record_log(
                level=record.levelname,
                logger_name=record.name,
                message=message,
            )
        except Exception:
            # Never let the logging handler crash — that would be catastrophic
            self.handleError(record)
