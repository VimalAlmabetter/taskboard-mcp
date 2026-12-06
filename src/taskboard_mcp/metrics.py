"""Prometheus metrics + a FastMCP middleware that records every tool call."""

from __future__ import annotations

import logging
import time

from fastmcp.server.middleware import Middleware, MiddlewareContext
from prometheus_client import Counter, Histogram

log = logging.getLogger("taskboard.tools")

TOOL_CALLS = Counter("taskboard_tool_calls_total", "MCP tool calls", ["tool", "outcome"])
TOOL_LATENCY = Histogram("taskboard_tool_duration_seconds", "MCP tool call latency", ["tool"])


class MetricsMiddleware(Middleware):
    async def on_call_tool(self, context: MiddlewareContext, call_next):
        tool = context.message.name
        start = time.perf_counter()
        outcome = "error"
        try:
            result = await call_next(context)
            outcome = "ok"
            return result
        finally:
            elapsed = time.perf_counter() - start
            TOOL_CALLS.labels(tool=tool, outcome=outcome).inc()
            TOOL_LATENCY.labels(tool=tool).observe(elapsed)
            log.info(
                "tool call",
                extra={"tool": tool, "duration_ms": round(elapsed * 1000, 2), "outcome": outcome},
            )
