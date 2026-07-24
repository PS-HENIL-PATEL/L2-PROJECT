# =============================================================================
# MCP NEXUS — Observability Data Models
# =============================================================================
#
# PURPOSE:
# --------
# Defines all data structures used by the observability subsystem.
# These are pure data containers (dataclasses / TypedDicts) with no logic.
#
# DESIGN PATTERN: Data Transfer Objects (DTOs)
# These models flow from the collector → API routes → JSON responses → frontend.
# Using dataclasses means zero serialization overhead and easy dict conversion.
# =============================================================================

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from enum import Enum


# =============================================================================
# ENUMS
# =============================================================================

class SpanStatus(str, Enum):
    """Lifecycle status of a trace span."""
    RUNNING = "running"
    SUCCESS = "success"
    ERROR = "error"


class LogLevel(str, Enum):
    """Standard log severity levels."""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


# =============================================================================
# SPANS & TRACES
# =============================================================================

@dataclass
class Span:
    """
    Represents a single unit of work within a distributed trace.

    A span has:
    - A name describing the operation (e.g., "llm.call.gemini", "tool.call.weather")
    - Start/end timestamps for latency calculation
    - Attributes (key-value metadata)
    - A status (running | success | error)

    This mirrors the OpenTelemetry Span model at a simplified level.
    """
    span_id: str
    trace_id: str
    name: str
    start_time: float = field(default_factory=time.time)
    end_time: Optional[float] = None
    status: SpanStatus = SpanStatus.RUNNING
    attributes: Dict[str, Any] = field(default_factory=dict)
    error_message: Optional[str] = None

    @property
    def duration_ms(self) -> Optional[float]:
        """Duration in milliseconds. None if span hasn't ended."""
        if self.end_time is None:
            return None
        return (self.end_time - self.start_time) * 1000

    def end(self, status: SpanStatus = SpanStatus.SUCCESS, error: str = None):
        """Mark this span as complete."""
        self.end_time = time.time()
        self.status = status
        if error:
            self.error_message = error

    def to_dict(self) -> Dict[str, Any]:
        return {
            "span_id": self.span_id,
            "trace_id": self.trace_id,
            "name": self.name,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_ms": self.duration_ms,
            "status": self.status.value,
            "attributes": self.attributes,
            "error_message": self.error_message,
        }


@dataclass
class Trace:
    """
    Represents an end-to-end request lifecycle across all system components.

    One Trace per user chat request. Contains multiple Spans:
    - Root span: entire generate_response() call
    - Child spans: each LLM call, each tool execution, each HTTP request

    This mirrors the OpenTelemetry Trace model.
    """
    trace_id: str
    name: str
    start_time: float = field(default_factory=time.time)
    end_time: Optional[float] = None
    status: SpanStatus = SpanStatus.RUNNING
    spans: List[Span] = field(default_factory=list)
    attributes: Dict[str, Any] = field(default_factory=dict)
    user_prompt: Optional[str] = None

    @property
    def duration_ms(self) -> Optional[float]:
        if self.end_time is None:
            return None
        return (self.end_time - self.start_time) * 1000

    @property
    def span_count(self) -> int:
        return len(self.spans)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "name": self.name,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_ms": self.duration_ms,
            "status": self.status.value,
            "span_count": self.span_count,
            "spans": [s.to_dict() for s in self.spans],
            "attributes": self.attributes,
            "user_prompt": self.user_prompt,
        }


# =============================================================================
# METRICS
# =============================================================================

@dataclass
class HistogramBucket:
    """A single time-series data point for sparkline charts."""
    timestamp: float
    value: float


@dataclass
class CounterMetric:
    """An ever-increasing counter (e.g., total_requests, total_errors)."""
    name: str
    value: int = 0
    labels: Dict[str, str] = field(default_factory=dict)

    def inc(self, amount: int = 1):
        self.value += amount

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "value": self.value, "labels": self.labels}


@dataclass
class GaugeMetric:
    """A value that can go up or down (e.g., active_connections, cpu_percent)."""
    name: str
    value: float = 0.0
    unit: str = ""

    def set(self, value: float):
        self.value = value

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "value": self.value, "unit": self.unit}


@dataclass
class HistogramMetric:
    """
    Tracks a distribution of values (e.g., latency histogram).
    Stores recent samples for sparklines plus running statistics.
    """
    name: str
    unit: str = "ms"
    samples: List[HistogramBucket] = field(default_factory=list)
    _total: float = 0.0
    _count: int = 0
    _min: float = float("inf")
    _max: float = 0.0
    max_samples: int = 100

    def observe(self, value: float):
        """Record a single observation."""
        self.samples.append(HistogramBucket(timestamp=time.time(), value=value))
        if len(self.samples) > self.max_samples:
            self.samples.pop(0)
        self._total += value
        self._count += 1
        if value < self._min:
            self._min = value
        if value > self._max:
            self._max = value

    @property
    def mean(self) -> float:
        return self._total / self._count if self._count > 0 else 0.0

    @property
    def p95(self) -> float:
        """95th percentile of all stored samples."""
        if not self.samples:
            return 0.0
        sorted_vals = sorted(s.value for s in self.samples)
        idx = int(len(sorted_vals) * 0.95)
        return sorted_vals[min(idx, len(sorted_vals) - 1)]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "unit": self.unit,
            "count": self._count,
            "mean": round(self.mean, 2),
            "min": round(self._min if self._min != float("inf") else 0.0, 2),
            "max": round(self._max, 2),
            "p95": round(self.p95, 2),
            "samples": [{"t": s.timestamp, "v": round(s.value, 2)} for s in self.samples[-50:]],
        }


# =============================================================================
# STRUCTURED LOGS
# =============================================================================

@dataclass
class LogEntry:
    """A single structured log record captured for the Logs viewer."""
    timestamp: float
    level: str
    logger_name: str
    message: str
    entry_id: str = field(default_factory=lambda: str(int(time.time() * 1000000)))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.entry_id,
            "timestamp": self.timestamp,
            "level": self.level,
            "logger": self.logger_name,
            "message": self.message,
        }


# =============================================================================
# ERROR RECORDS
# =============================================================================

@dataclass
class ErrorRecord:
    """Captures an exception with context for the Error Tracker."""
    timestamp: float
    error_type: str
    message: str
    traceback: Optional[str]
    context: Dict[str, Any] = field(default_factory=dict)
    error_id: str = field(default_factory=lambda: str(int(time.time() * 1000000)))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.error_id,
            "timestamp": self.timestamp,
            "error_type": self.error_type,
            "message": self.message,
            "traceback": self.traceback,
            "context": self.context,
        }


# =============================================================================
# SYSTEM SNAPSHOT
# =============================================================================

@dataclass
class SystemSnapshot:
    """A point-in-time sample of system resource usage."""
    timestamp: float
    cpu_percent: Optional[float]
    memory_percent: Optional[float]
    memory_used_mb: Optional[float]
    memory_total_mb: Optional[float]
    disk_percent: Optional[float]
    disk_used_gb: Optional[float]
    disk_total_gb: Optional[float]
    network_bytes_sent: Optional[int]
    network_bytes_recv: Optional[int]
    process_memory_mb: Optional[float]
    process_cpu_percent: Optional[float]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "cpu_percent": self.cpu_percent,
            "memory_percent": self.memory_percent,
            "memory_used_mb": self.memory_used_mb,
            "memory_total_mb": self.memory_total_mb,
            "disk_percent": self.disk_percent,
            "disk_used_gb": self.disk_used_gb,
            "disk_total_gb": self.disk_total_gb,
            "network_bytes_sent": self.network_bytes_sent,
            "network_bytes_recv": self.network_bytes_recv,
            "process_memory_mb": self.process_memory_mb,
            "process_cpu_percent": self.process_cpu_percent,
        }


# =============================================================================
# LLM CALL RECORD
# =============================================================================

@dataclass
class LLMCallRecord:
    """Records a single LLM API call for analytics."""
    timestamp: float
    provider: str
    model: str
    duration_ms: float
    success: bool
    prompt_tokens_est: int = 0
    completion_tokens_est: int = 0
    tool_calls_made: int = 0
    error: Optional[str] = None
    record_id: str = field(default_factory=lambda: str(int(time.time() * 1000000)))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.record_id,
            "timestamp": self.timestamp,
            "provider": self.provider,
            "model": self.model,
            "duration_ms": round(self.duration_ms, 2),
            "success": self.success,
            "prompt_tokens_est": self.prompt_tokens_est,
            "completion_tokens_est": self.completion_tokens_est,
            "tool_calls_made": self.tool_calls_made,
            "error": self.error,
        }


# =============================================================================
# TOOL CALL RECORD
# =============================================================================

@dataclass
class ToolCallRecord:
    """Records a single MCP tool execution for the Tool Metrics view."""
    timestamp: float
    tool_name: str
    server_name: str
    duration_ms: float
    success: bool
    error: Optional[str] = None
    args_summary: Optional[str] = None
    record_id: str = field(default_factory=lambda: str(int(time.time() * 1000000)))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.record_id,
            "timestamp": self.timestamp,
            "tool_name": self.tool_name,
            "server_name": self.server_name,
            "duration_ms": round(self.duration_ms, 2),
            "success": self.success,
            "error": self.error,
            "args_summary": self.args_summary,
        }


# =============================================================================
# HTTP REQUEST RECORD
# =============================================================================

@dataclass
class HTTPRequestRecord:
    """Records a single HTTP request for API monitoring."""
    timestamp: float
    method: str
    path: str
    status_code: int
    duration_ms: float
    client_host: str = "unknown"
    record_id: str = field(default_factory=lambda: str(int(time.time() * 1000000)))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.record_id,
            "timestamp": self.timestamp,
            "method": self.method,
            "path": self.path,
            "status_code": self.status_code,
            "duration_ms": round(self.duration_ms, 2),
            "client_host": self.client_host,
        }
