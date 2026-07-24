# =============================================================================
# MCP NEXUS — System Resource Monitor
# =============================================================================
#
# PURPOSE:
# --------
# Runs as a background asyncio task that periodically samples system resource
# usage (CPU, memory, disk, network, process) using psutil and feeds the
# data into the ObservabilityCollector.
#
# WHY psutil?
# -----------
# psutil is a cross-platform library that provides Python access to the same
# information available via /proc (Linux), sysctl (macOS), and WMI (Windows).
# It's used by monitoring tools like Datadog, Prometheus node_exporter, and
# Glances. It's very likely already installed transitively.
#
# GRACEFUL DEGRADATION:
# ---------------------
# If psutil is not installed, SystemMonitor logs a warning and returns
# empty snapshots. The rest of the observability platform continues to work.
# =============================================================================

import asyncio
import logging
import time
from typing import Optional

from app.observability.models import SystemSnapshot

logger = logging.getLogger(__name__)

# How often to sample system resources (seconds)
SAMPLE_INTERVAL = 5


class SystemMonitor:
    """
    Background task that samples system resources and feeds ObservabilityCollector.

    Usage:
        monitor = SystemMonitor(collector)
        task = asyncio.create_task(monitor.run())
        # ... application runs ...
        task.cancel()
    """

    def __init__(self, collector):
        self.collector = collector
        self._psutil = None
        self._process = None
        self._running = False

        # Try to import psutil once
        try:
            import psutil
            self._psutil = psutil
            self._process = psutil.Process()
            logger.info("SystemMonitor: psutil available — system metrics enabled")
        except ImportError:
            logger.warning(
                "SystemMonitor: psutil not installed — system metrics disabled. "
                "Install with: pip install psutil"
            )

    async def run(self) -> None:
        """
        Main monitoring loop. Runs forever until cancelled.
        Samples system resources every SAMPLE_INTERVAL seconds.
        """
        self._running = True
        logger.info("SystemMonitor started (interval=%ds)", SAMPLE_INTERVAL)

        # Initial CPU percent call — psutil requires a first call before
        # measurements are meaningful (it computes delta since last call)
        if self._psutil:
            self._psutil.cpu_percent(interval=None)

        while self._running:
            try:
                snapshot = await self._sample()
                self.collector.record_system_snapshot(snapshot)
            except Exception as exc:
                logger.error("SystemMonitor sampling error: %s", exc)

            await asyncio.sleep(SAMPLE_INTERVAL)

    async def _sample(self) -> SystemSnapshot:
        """
        Collect a single resource snapshot.
        Runs psutil calls in the executor to avoid blocking the event loop.
        """
        loop = asyncio.get_event_loop()
        
        if self._psutil is None:
            # Return empty snapshot if psutil not available
            return SystemSnapshot(
                timestamp=time.time(),
                cpu_percent=None,
                memory_percent=None,
                memory_used_mb=None,
                memory_total_mb=None,
                disk_percent=None,
                disk_used_gb=None,
                disk_total_gb=None,
                network_bytes_sent=None,
                network_bytes_recv=None,
                process_memory_mb=None,
                process_cpu_percent=None,
            )

        # Run blocking psutil calls in thread pool to avoid blocking asyncio
        snapshot = await loop.run_in_executor(None, self._collect_sync)
        return snapshot

    def _collect_sync(self) -> SystemSnapshot:
        """Synchronous resource collection — called from thread pool."""
        psutil = self._psutil

        try:
            cpu = psutil.cpu_percent(interval=None)
        except Exception:
            cpu = None

        try:
            mem = psutil.virtual_memory()
            mem_percent = mem.percent
            mem_used_mb = round(mem.used / 1024 / 1024, 1)
            mem_total_mb = round(mem.total / 1024 / 1024, 1)
        except Exception:
            mem_percent = mem_used_mb = mem_total_mb = None

        try:
            disk = psutil.disk_usage("/")
            disk_percent = disk.percent
            disk_used_gb = round(disk.used / 1024 / 1024 / 1024, 2)
            disk_total_gb = round(disk.total / 1024 / 1024 / 1024, 2)
        except Exception:
            disk_percent = disk_used_gb = disk_total_gb = None

        try:
            net = psutil.net_io_counters()
            net_sent = net.bytes_sent
            net_recv = net.bytes_recv
        except Exception:
            net_sent = net_recv = None

        try:
            proc_mem = round(self._process.memory_info().rss / 1024 / 1024, 1)
            proc_cpu = self._process.cpu_percent(interval=None)
        except Exception:
            proc_mem = proc_cpu = None

        return SystemSnapshot(
            timestamp=time.time(),
            cpu_percent=cpu,
            memory_percent=mem_percent,
            memory_used_mb=mem_used_mb,
            memory_total_mb=mem_total_mb,
            disk_percent=disk_percent,
            disk_used_gb=disk_used_gb,
            disk_total_gb=disk_total_gb,
            network_bytes_sent=net_sent,
            network_bytes_recv=net_recv,
            process_memory_mb=proc_mem,
            process_cpu_percent=proc_cpu,
        )

    def stop(self) -> None:
        """Signal the monitor to stop."""
        self._running = False
