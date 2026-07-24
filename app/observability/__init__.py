# =============================================================================
# MCP NEXUS — Observability Package
# =============================================================================
#
# PURPOSE:
# --------
# Provides a production-grade, in-memory observability platform that captures:
#   - HTTP request metrics (latency, status codes, error rates)
#   - LLM call telemetry (provider, model, token estimates, latency)
#   - MCP tool execution history (name, server, duration, success/error)
#   - Distributed traces with span-level granularity
#   - Structured log capture with level filtering
#   - Error tracking with stack traces
#   - System resource monitoring (CPU, memory, disk, network)
#
# DESIGN:
# -------
# All data is stored in bounded in-memory deques — no external database or
# monitoring infrastructure required. This mirrors the OpenTelemetry SDK's
# in-memory exporter pattern, making it trivial to swap in a real exporter
# (Prometheus, OTLP) when moving to production.
#
# The package exposes a singleton ObservabilityCollector that integrates with
# the existing EventBus for zero-coupling instrumentation.
# =============================================================================

from app.observability.collector import ObservabilityCollector, get_collector

__all__ = ["ObservabilityCollector", "get_collector"]
