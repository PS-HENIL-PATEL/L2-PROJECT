# =============================================================================
# MCP NEXUS — Observability Collector (Central In-Memory Store)
# =============================================================================
#
# PURPOSE:
# --------
# The ObservabilityCollector is the central hub that:
#   1. Receives events from the EventBus (wildcard subscriber)
#   2. Provides direct instrumentation methods for middleware + orchestrator
#   3. Stores bounded history of metrics, traces, logs, errors, and tool calls
#   4. Exposes query methods for the /api/v1/observability/* routes
#
# DESIGN PATTERN: Facade + Observer
# - Observer: subscribes to ALL EventBus events via wildcard
# - Facade: presents a clean API to the routes, hiding internal storage details
#
# THREAD SAFETY:
# This runs in a single-process asyncio environment (FastAPI + Uvicorn).
# Collections.deque is thread-safe for append/popleft, so no locking needed
# for basic operations. For multi-worker setups, you'd use Redis + OTLP.
# =============================================================================

from __future__ import annotations

import asyncio
import logging
import time
import traceback
from collections import deque, defaultdict
from functools import lru_cache
from typing import Any, Dict, List, Optional
from uuid import uuid4

from app.observability.models import (
    Span, Trace, SpanStatus,
    LogEntry, ErrorRecord, SystemSnapshot,
    LLMCallRecord, ToolCallRecord, HTTPRequestRecord,
    CounterMetric, GaugeMetric, HistogramMetric,
)

logger = logging.getLogger(__name__)

# Maximum items to keep in each bounded history deque
MAX_TRACES = 200
MAX_LOGS = 1000
MAX_ERRORS = 200
MAX_TOOL_CALLS = 500
MAX_LLM_CALLS = 200
MAX_HTTP_REQUESTS = 500
MAX_SYSTEM_SNAPSHOTS = 120  # 120 × 5s = 10 minutes of system history


class ObservabilityCollector:
    """
    Central in-memory store for all observability data.

    Usage pattern:
        collector = get_collector()

        # From middleware:
        collector.record_http_request(method, path, status, duration_ms)

        # From LLM orchestrator:
        collector.record_llm_call(provider, model, duration_ms, success)

        # From anywhere:
        collector.record_error(exception, context={})
    """

    def __init__(self):
        # --- Bounded history deques ---
        self._traces: deque[Trace] = deque(maxlen=MAX_TRACES)
        self._logs: deque[LogEntry] = deque(maxlen=MAX_LOGS)
        self._errors: deque[ErrorRecord] = deque(maxlen=MAX_ERRORS)
        self._tool_calls: deque[ToolCallRecord] = deque(maxlen=MAX_TOOL_CALLS)
        self._llm_calls: deque[LLMCallRecord] = deque(maxlen=MAX_LLM_CALLS)
        self._http_requests: deque[HTTPRequestRecord] = deque(maxlen=MAX_HTTP_REQUESTS)
        self._system_snapshots: deque[SystemSnapshot] = deque(maxlen=MAX_SYSTEM_SNAPSHOTS)

        # --- Active traces (keyed by trace_id, removed when complete) ---
        self._active_traces: Dict[str, Trace] = {}

        # --- Counters ---
        self._counters: Dict[str, int] = defaultdict(int)
        
        # --- Histograms ---
        self._http_latency = HistogramMetric("http.request.duration", "ms")
        self._llm_latency = HistogramMetric("llm.call.duration", "ms")
        self._tool_latency = HistogramMetric("tool.call.duration", "ms")

        # --- Provider breakdown ---
        self._llm_provider_counts: Dict[str, int] = defaultdict(int)
        self._tool_server_counts: Dict[str, int] = defaultdict(int)
        self._http_status_counts: Dict[str, int] = defaultdict(int)

        # --- SSE listeners (for real-time push) ---
        self._stream_listeners: List[asyncio.Queue] = []

        # --- App start time for uptime calculation ---
        self._start_time = time.time()

        logger.info("ObservabilityCollector initialized")

    # =========================================================================
    # HTTP REQUEST RECORDING
    # =========================================================================

    def record_http_request(
        self,
        method: str,
        path: str,
        status_code: int,
        duration_ms: float,
        client_host: str = "unknown",
    ) -> None:
        """Record a completed HTTP request."""
        record = HTTPRequestRecord(
            timestamp=time.time(),
            method=method,
            path=path,
            status_code=status_code,
            duration_ms=duration_ms,
            client_host=client_host,
        )
        self._http_requests.append(record)
        self._http_latency.observe(duration_ms)
        self._counters["http.requests.total"] += 1
        
        status_bucket = f"{status_code // 100}xx"
        self._http_status_counts[status_bucket] += 1

        if status_code >= 500:
            self._counters["http.requests.5xx"] += 1
        elif status_code >= 400:
            self._counters["http.requests.4xx"] += 1

        self._safe_push_event("http.request", record.to_dict())

    def _safe_push_event(self, event_type: str, data: Dict[str, Any]) -> None:
        """Safely schedule _push_event without throwing if loop is missing."""
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self._push_event(event_type, data))
        except Exception:
            pass

    # =========================================================================
    # LLM CALL RECORDING
    # =========================================================================

    def record_llm_call(
        self,
        provider: str,
        model: str,
        duration_ms: float,
        success: bool,
        prompt_tokens_est: int = 0,
        completion_tokens_est: int = 0,
        tool_calls_made: int = 0,
        error: Optional[str] = None,
    ) -> None:
        """Record a completed LLM API call."""
        record = LLMCallRecord(
            timestamp=time.time(),
            provider=provider,
            model=model,
            duration_ms=duration_ms,
            success=success,
            prompt_tokens_est=prompt_tokens_est,
            completion_tokens_est=completion_tokens_est,
            tool_calls_made=tool_calls_made,
            error=error,
        )
        self._llm_calls.append(record)
        self._llm_latency.observe(duration_ms)
        self._counters["llm.calls.total"] += 1
        self._counters[f"llm.calls.{provider}"] += 1
        self._counters["llm.tokens.prompt"] += prompt_tokens_est
        self._counters["llm.tokens.completion"] += completion_tokens_est
        self._llm_provider_counts[provider] += 1

        if not success:
            self._counters["llm.calls.errors"] += 1

        self._safe_push_event("llm.call", record.to_dict())

    # =========================================================================
    # TOOL CALL RECORDING
    # =========================================================================

    def record_tool_call(
        self,
        tool_name: str,
        server_name: str,
        duration_ms: float,
        success: bool,
        error: Optional[str] = None,
        args_summary: Optional[str] = None,
    ) -> None:
        """Record a completed MCP tool execution."""
        record = ToolCallRecord(
            timestamp=time.time(),
            tool_name=tool_name,
            server_name=server_name,
            duration_ms=duration_ms,
            success=success,
            error=error,
            args_summary=args_summary,
        )
        self._tool_calls.append(record)
        self._tool_latency.observe(duration_ms)
        self._counters["tool.calls.total"] += 1
        self._counters[f"tool.calls.{tool_name}"] += 1
        self._tool_server_counts[server_name] += 1

        if not success:
            self._counters["tool.calls.errors"] += 1

        self._safe_push_event("tool.call", record.to_dict())

    # =========================================================================
    # TRACE MANAGEMENT
    # =========================================================================

    def start_trace(
        self,
        name: str,
        user_prompt: Optional[str] = None,
        attributes: Optional[Dict[str, Any]] = None,
    ) -> Trace:
        """Create and register a new trace. Returns the Trace for adding spans."""
        trace_id = str(uuid4())[:16]
        trace = Trace(
            trace_id=trace_id,
            name=name,
            user_prompt=user_prompt[:200] if user_prompt else None,
            attributes=attributes or {},
        )
        self._active_traces[trace_id] = trace
        self._counters["traces.total"] += 1
        logger.debug("Trace started: %s (%s)", name, trace_id)
        return trace

    def add_span(self, trace: Trace, span_name: str, attributes: Optional[Dict[str, Any]] = None) -> Span:
        """Add a child span to an active trace."""
        span = Span(
            span_id=str(uuid4())[:12],
            trace_id=trace.trace_id,
            name=span_name,
            attributes=attributes or {},
        )
        trace.spans.append(span)
        return span

    def end_trace(self, trace: Trace, status: SpanStatus = SpanStatus.SUCCESS) -> None:
        """Finalize a trace and move it to the completed store."""
        trace.end_time = time.time()
        trace.status = status
        self._active_traces.pop(trace.trace_id, None)
        self._traces.append(trace)
        logger.debug("Trace ended: %s (%.0fms)", trace.name, trace.duration_ms or 0)

    # =========================================================================
    # LOG CAPTURE
    # =========================================================================

    def record_log(self, level: str, logger_name: str, message: str) -> None:
        """Capture a structured log entry."""
        entry = LogEntry(
            timestamp=time.time(),
            level=level,
            logger_name=logger_name,
            message=message,
        )
        self._logs.append(entry)
        self._counters[f"logs.{level.lower()}"] += 1

        # Push error-level logs immediately to SSE stream
        if level in ("ERROR", "CRITICAL"):
            self._safe_push_event("log.error", entry.to_dict())

    # =========================================================================
    # ERROR TRACKING
    # =========================================================================

    def record_error(
        self,
        exc: Exception,
        context: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Capture an exception with its full stack trace."""
        tb_str = traceback.format_exc()
        record = ErrorRecord(
            timestamp=time.time(),
            error_type=type(exc).__name__,
            message=str(exc),
            traceback=tb_str if tb_str.strip() != "NoneType: None" else None,
            context=context or {},
        )
        self._errors.append(record)
        self._counters["errors.total"] += 1
        self._counters[f"errors.{type(exc).__name__}"] += 1
        self._safe_push_event("error", record.to_dict())

    # =========================================================================
    # SYSTEM SNAPSHOT INGESTION
    # =========================================================================

    def record_system_snapshot(self, snapshot: SystemSnapshot) -> None:
        """Store a system resource snapshot from SystemMonitor."""
        self._system_snapshots.append(snapshot)
        self._safe_push_event("system.snapshot", snapshot.to_dict())

    # =========================================================================
    # QUERY METHODS
    # =========================================================================

    def get_summary(self) -> Dict[str, Any]:
        """
        Returns the high-level health summary for the Overview dashboard.
        """
        uptime_seconds = int(time.time() - self._start_time)
        total_req = self._counters.get("http.requests.total", 0)
        total_errors = self._counters.get("http.requests.5xx", 0)
        error_rate = (total_errors / total_req * 100) if total_req > 0 else 0.0

        latest_snapshot = self._system_snapshots[-1].to_dict() if self._system_snapshots else None

        return {
            "status": "healthy",
            "uptime_seconds": uptime_seconds,
            "uptime_human": _format_uptime(uptime_seconds),
            "total_http_requests": total_req,
            "error_rate_percent": round(error_rate, 2),
            "total_llm_calls": self._counters.get("llm.calls.total", 0),
            "total_tool_calls": self._counters.get("tool.calls.total", 0),
            "total_errors": self._counters.get("errors.total", 0),
            "total_traces": self._counters.get("traces.total", 0),
            "total_prompt_tokens": self._counters.get("llm.tokens.prompt", 0),
            "total_completion_tokens": self._counters.get("llm.tokens.completion", 0),
            "http_latency_p95_ms": self._http_latency.p95,
            "llm_latency_mean_ms": round(self._llm_latency.mean, 2),
            "tool_latency_mean_ms": round(self._tool_latency.mean, 2),
            "active_traces": len(self._active_traces),
            "system": latest_snapshot,
        }

    def get_metrics(self) -> Dict[str, Any]:
        """Returns all counters, gauges, and histograms."""
        return {
            "counters": dict(self._counters),
            "histograms": {
                "http_latency": self._http_latency.to_dict(),
                "llm_latency": self._llm_latency.to_dict(),
                "tool_latency": self._tool_latency.to_dict(),
            },
            "provider_distribution": dict(self._llm_provider_counts),
            "tool_server_distribution": dict(self._tool_server_counts),
            "http_status_distribution": dict(self._http_status_counts),
        }

    def get_traces(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Returns recent completed traces (newest first), without spans."""
        traces = list(reversed(list(self._traces)))[:limit]
        return [{
            "trace_id": t.trace_id,
            "name": t.name,
            "start_time": t.start_time,
            "end_time": t.end_time,
            "duration_ms": t.duration_ms,
            "status": t.status.value,
            "span_count": t.span_count,
            "user_prompt": t.user_prompt,
        } for t in traces]

    def get_trace_detail(self, trace_id: str) -> Optional[Dict[str, Any]]:
        """Returns a single trace with all its spans."""
        # Check active first
        if trace_id in self._active_traces:
            return self._active_traces[trace_id].to_dict()
        # Then completed
        for t in reversed(list(self._traces)):
            if t.trace_id == trace_id:
                return t.to_dict()
        return None

    def get_logs(self, level: Optional[str] = None, limit: int = 200, search: Optional[str] = None) -> List[Dict[str, Any]]:
        """Returns recent log entries, optionally filtered by level and search term."""
        entries = list(reversed(list(self._logs)))
        if level and level.upper() != "ALL":
            entries = [e for e in entries if e.level == level.upper()]
        if search:
            search_lower = search.lower()
            entries = [e for e in entries if search_lower in e.message.lower() or search_lower in e.logger_name.lower()]
        return [e.to_dict() for e in entries[:limit]]

    def get_errors(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Returns recent error records (newest first)."""
        return [e.to_dict() for e in reversed(list(self._errors))][:limit]

    def get_system_snapshots(self, limit: int = 60) -> List[Dict[str, Any]]:
        """Returns recent system resource snapshots."""
        snaps = list(reversed(list(self._system_snapshots)))[:limit]
        return [s.to_dict() for s in snaps]

    def get_llm_analytics(self) -> Dict[str, Any]:
        """Returns LLM usage analytics for the LLM Analytics tab."""
        calls = list(reversed(list(self._llm_calls)))
        return {
            "total_calls": len(calls),
            "calls": [c.to_dict() for c in calls[:100]],
            "provider_distribution": dict(self._llm_provider_counts),
            "latency_histogram": self._llm_latency.to_dict(),
            "total_prompt_tokens": self._counters.get("llm.tokens.prompt", 0),
            "total_completion_tokens": self._counters.get("llm.tokens.completion", 0),
            "error_rate": round(
                self._counters.get("llm.calls.errors", 0) / max(self._counters.get("llm.calls.total", 1), 1) * 100, 2
            ),
        }

    def get_tool_metrics(self) -> Dict[str, Any]:
        """Returns tool execution metrics for the Tool Metrics tab."""
        calls = list(reversed(list(self._tool_calls)))
        
        # Per-tool aggregation
        per_tool: Dict[str, Dict] = {}
        for c in calls:
            if c.tool_name not in per_tool:
                per_tool[c.tool_name] = {
                    "tool_name": c.tool_name,
                    "server_name": c.server_name,
                    "total_calls": 0,
                    "success_calls": 0,
                    "total_duration_ms": 0.0,
                }
            per_tool[c.tool_name]["total_calls"] += 1
            if c.success:
                per_tool[c.tool_name]["success_calls"] += 1
            per_tool[c.tool_name]["total_duration_ms"] += c.duration_ms

        # Add computed fields
        for t in per_tool.values():
            n = t["total_calls"]
            t["avg_duration_ms"] = round(t["total_duration_ms"] / n, 2) if n > 0 else 0
            t["error_count"] = t["total_calls"] - t["success_calls"]
            t["success_rate"] = round(t["success_calls"] / n * 100, 1) if n > 0 else 0

        return {
            "total_calls": self._counters.get("tool.calls.total", 0),
            "error_calls": self._counters.get("tool.calls.errors", 0),
            "calls": [c.to_dict() for c in calls[:100]],
            "per_tool": sorted(per_tool.values(), key=lambda x: x["total_calls"], reverse=True),
            "server_distribution": dict(self._tool_server_counts),
            "latency_histogram": self._tool_latency.to_dict(),
        }

    def get_http_requests(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Returns recent HTTP requests."""
        reqs = list(reversed(list(self._http_requests)))[:limit]
        return [r.to_dict() for r in reqs]

    # =========================================================================
    # SSE STREAMING
    # =========================================================================

    async def subscribe_stream(self) -> asyncio.Queue:
        """Subscribe to the real-time event stream (for SSE)."""
        q: asyncio.Queue = asyncio.Queue(maxsize=200)
        self._stream_listeners.append(q)
        logger.debug("Observability stream subscriber added. Total: %d", len(self._stream_listeners))
        return q

    def unsubscribe_stream(self, q: asyncio.Queue) -> None:
        """Remove an SSE subscriber queue."""
        if q in self._stream_listeners:
            self._stream_listeners.remove(q)
            logger.debug("Observability stream subscriber removed. Total: %d", len(self._stream_listeners))

    async def _push_event(self, event_type: str, data: Dict[str, Any]) -> None:
        """Push a real-time event to all SSE subscribers."""
        payload = {"type": event_type, "data": data, "ts": time.time()}
        for q in list(self._stream_listeners):
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                pass  # Slow consumer — drop gracefully


# =============================================================================
# UTILITIES
# =============================================================================

def _format_uptime(seconds: int) -> str:
    """Format uptime seconds into a human-readable string."""
    if seconds < 60:
        return f"{seconds}s"
    elif seconds < 3600:
        m, s = divmod(seconds, 60)
        return f"{m}m {s}s"
    else:
        h, rem = divmod(seconds, 3600)
        m = rem // 60
        return f"{h}h {m}m"


# =============================================================================
# SINGLETON
# =============================================================================

_collector_instance: Optional[ObservabilityCollector] = None


@lru_cache(maxsize=1)
def get_collector() -> ObservabilityCollector:
    """
    Returns the singleton ObservabilityCollector.

    Using @lru_cache ensures exactly one instance exists for the entire
    application lifecycle, consistent with how we handle EventBus and ClientManager.
    """
    logger.debug("Creating ObservabilityCollector singleton")
    return ObservabilityCollector()
