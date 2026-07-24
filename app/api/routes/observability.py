# =============================================================================
# MCP NEXUS — Observability API Routes
# =============================================================================
#
# PURPOSE:
# --------
# Exposes the ObservabilityCollector's data via REST + SSE endpoints.
# These are consumed by the frontend Observability dashboard.
#
# ENDPOINTS:
#   GET  /api/v1/observability/summary          — High-level health overview
#   GET  /api/v1/observability/metrics          — All metrics (counters + histograms)
#   GET  /api/v1/observability/traces           — Recent request traces
#   GET  /api/v1/observability/traces/{id}      — Full trace detail with spans
#   GET  /api/v1/observability/logs             — Structured log entries
#   GET  /api/v1/observability/errors           — Recent errors with stack traces
#   GET  /api/v1/observability/system           — System resource snapshots
#   GET  /api/v1/observability/llm              — LLM usage analytics
#   GET  /api/v1/observability/tools            — Tool execution metrics
#   GET  /api/v1/observability/http-requests    — HTTP request history
#   GET  /api/v1/observability/stream           — SSE: real-time event stream
# =============================================================================

import asyncio
import json
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse

from app.observability.collector import ObservabilityCollector, get_collector

router = APIRouter(prefix="/observability", tags=["Observability"])
logger = logging.getLogger(__name__)


# =============================================================================
# DEPENDENCY
# =============================================================================

def get_obs_collector() -> ObservabilityCollector:
    return get_collector()


# =============================================================================
# ENDPOINTS
# =============================================================================

@router.get("/summary")
async def get_summary(
    collector: ObservabilityCollector = Depends(get_obs_collector),
) -> Dict[str, Any]:
    """
    Returns a high-level health overview suitable for the Overview dashboard card.
    Includes uptime, request counts, error rates, LLM/tool usage, and the latest
    system snapshot.
    """
    return collector.get_summary()


@router.get("/metrics")
async def get_metrics(
    collector: ObservabilityCollector = Depends(get_obs_collector),
) -> Dict[str, Any]:
    """
    Returns all raw metrics: counters, histograms with time-series samples,
    and distribution breakdowns.
    """
    return collector.get_metrics()


@router.get("/traces")
async def list_traces(
    limit: int = Query(50, ge=1, le=200),
    collector: ObservabilityCollector = Depends(get_obs_collector),
) -> List[Dict[str, Any]]:
    """
    Returns recent completed request traces (summary only, no spans).
    Use /traces/{id} to get full trace with spans.
    """
    return collector.get_traces(limit=limit)


@router.get("/traces/{trace_id}")
async def get_trace_detail(
    trace_id: str,
    collector: ObservabilityCollector = Depends(get_obs_collector),
) -> Dict[str, Any]:
    """
    Returns full trace detail including all spans with timing information.
    Used to render the waterfall diagram in the Traces tab.
    """
    trace = collector.get_trace_detail(trace_id)
    if trace is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"Trace '{trace_id}' not found")
    return trace


@router.get("/logs")
async def get_logs(
    level: Optional[str] = Query(None, description="Filter by log level: DEBUG, INFO, WARNING, ERROR, CRITICAL"),
    limit: int = Query(200, ge=1, le=1000),
    search: Optional[str] = Query(None, description="Full-text search in message and logger name"),
    collector: ObservabilityCollector = Depends(get_obs_collector),
) -> List[Dict[str, Any]]:
    """
    Returns structured log entries with optional level filter and full-text search.
    """
    return collector.get_logs(level=level, limit=limit, search=search)


@router.get("/errors")
async def get_errors(
    limit: int = Query(50, ge=1, le=200),
    collector: ObservabilityCollector = Depends(get_obs_collector),
) -> List[Dict[str, Any]]:
    """
    Returns recent error records including exception type, message, and stack traces.
    """
    return collector.get_errors(limit=limit)


@router.get("/system")
async def get_system_resources(
    limit: int = Query(60, ge=1, le=120),
    collector: ObservabilityCollector = Depends(get_obs_collector),
) -> Dict[str, Any]:
    """
    Returns system resource snapshots for CPU, memory, disk, and network gauges.
    Each snapshot is a 5-second sample from the SystemMonitor.
    """
    snapshots = collector.get_system_snapshots(limit=limit)
    latest = snapshots[0] if snapshots else {}
    return {
        "latest": latest,
        "history": snapshots,
    }


@router.get("/llm")
async def get_llm_analytics(
    collector: ObservabilityCollector = Depends(get_obs_collector),
) -> Dict[str, Any]:
    """
    Returns LLM usage analytics: provider distribution, token counts,
    latency histogram, and per-call history.
    """
    return collector.get_llm_analytics()


@router.get("/tools")
async def get_tool_metrics(
    collector: ObservabilityCollector = Depends(get_obs_collector),
) -> Dict[str, Any]:
    """
    Returns MCP tool execution metrics: per-tool success/error rates,
    latency data, server distribution, and recent call history.
    """
    return collector.get_tool_metrics()


@router.get("/http-requests")
async def get_http_requests(
    limit: int = Query(100, ge=1, le=500),
    collector: ObservabilityCollector = Depends(get_obs_collector),
) -> List[Dict[str, Any]]:
    """
    Returns recent HTTP request records with method, path, status, and latency.
    """
    return collector.get_http_requests(limit=limit)


@router.get("/stream")
async def stream_observability(
    request: Request,
    collector: ObservabilityCollector = Depends(get_obs_collector),
) -> StreamingResponse:
    """
    Real-time Server-Sent Events stream of observability events.

    The frontend subscribes to this endpoint to receive live updates
    without polling. Events are pushed as they happen:
    - http.request: A new HTTP request completed
    - llm.call: An LLM API call completed
    - tool.call: A tool execution completed
    - error: An exception was captured
    - system.snapshot: A new system resource sample is available
    - log.error: An ERROR/CRITICAL log was emitted
    """

    async def event_generator():
        queue = await collector.subscribe_stream()
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    payload = await asyncio.wait_for(queue.get(), timeout=3.0)
                    yield f"data: {json.dumps(payload)}\n\n"
                except asyncio.TimeoutError:
                    # Keepalive comment — prevents proxy timeouts
                    yield ": keepalive\n\n"
        finally:
            collector.unsubscribe_stream(queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
