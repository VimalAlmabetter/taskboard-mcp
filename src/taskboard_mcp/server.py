"""The FastMCP server: tools, a resource, a prompt and operational HTTP routes."""

from __future__ import annotations

import os
import socket
from typing import Annotated, Literal

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import Field
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from . import __version__
from .config import Settings
from .metrics import MetricsMiddleware
from .store import Priority, Task, TaskStore, build_store

POD_NAME = os.getenv("HOSTNAME", socket.gethostname())
# Image build version (Dockerfile sets APP_VERSION from the CI build arg, e.g. the git SHA)
APP_VERSION = os.getenv("APP_VERSION", __version__)


def _build_auth(settings: Settings):
    """Bearer-token auth for the MCP endpoint (operational routes stay open for probes).

    StaticTokenVerifier is fine for learning/local clusters. In production swap it for
    JWTVerifier / AzureProvider (Entra ID) - see notes chapter 07.
    """
    if not settings.api_token:
        return None
    from fastmcp.server.auth.providers.jwt import StaticTokenVerifier

    return StaticTokenVerifier(
        tokens={settings.api_token: {"client_id": "taskboard-client", "scopes": ["tasks"]}}
    )


def create_server(settings: Settings, store: TaskStore | None = None) -> FastMCP:
    store = store or build_store(settings.store_backend, settings.redis_url)

    mcp = FastMCP(
        name="taskboard-mcp",
        instructions="A tiny task board. Use create_task, list_tasks, complete_task, delete_task.",
        version=__version__,
        auth=_build_auth(settings),
        middleware=[MetricsMiddleware()],
        mask_error_details=settings.app_env == "prod",  # never leak stack traces in prod
    )

    # ------------------------------------------------------------------ tools
    @mcp.tool
    async def create_task(
        title: Annotated[str, Field(min_length=1, max_length=200, description="What to do")],
        priority: Priority = "medium",
    ) -> Task:
        """Create a new task on the board."""
        return await store.save(Task(title=title.strip(), priority=priority))

    @mcp.tool
    async def list_tasks(status: Literal["all", "open", "done"] = "all") -> list[Task]:
        """List tasks, optionally filtered by status."""
        tasks = await store.list()
        return tasks if status == "all" else [t for t in tasks if t.status == status]

    @mcp.tool
    async def complete_task(task_id: str) -> Task:
        """Mark a task as done."""
        task = await store.get(task_id)
        if task is None:
            raise ToolError(f"Task {task_id!r} not found")
        task.status = "done"
        return await store.save(task)

    @mcp.tool
    async def delete_task(task_id: str) -> dict:
        """Delete a task permanently."""
        if not await store.delete(task_id):
            raise ToolError(f"Task {task_id!r} not found")
        return {"deleted": task_id}

    @mcp.tool
    async def server_info() -> dict:
        """Which pod/version/backend answered? Handy to watch load balancing and rollouts."""
        return {
            "version": APP_VERSION,
            "env": settings.app_env,
            "pod": POD_NAME,
            "store_backend": store.backend,
            "stateless_http": settings.stateless_http,
        }

    # -------------------------------------------------------- resource + prompt
    @mcp.resource("taskboard://summary", mime_type="text/markdown")
    async def summary() -> str:
        """Markdown summary of the board."""
        tasks = await store.list()
        done = sum(t.status == "done" for t in tasks)
        lines = [f"# Taskboard ({done}/{len(tasks)} done)"]
        lines += [
            f"- [{'x' if t.status == 'done' else ' '}] {t.title} ({t.priority})" for t in tasks
        ]
        return "\n".join(lines)

    @mcp.prompt
    def plan_my_day(focus_hours: int = 6) -> str:
        """Ask the LLM to plan the day from the open tasks."""
        return (
            f"Read taskboard://summary, then build a plan for {focus_hours} focus hours. "
            "Do high-priority tasks first and call complete_task when I confirm one is done."
        )

    # ------------------------------------------------- operational HTTP routes
    @mcp.custom_route("/healthz", methods=["GET"])
    async def healthz(_: Request) -> Response:
        """Liveness: the process is up and the event loop answers. No dependency checks!"""
        return JSONResponse({"status": "ok"})

    @mcp.custom_route("/readyz", methods=["GET"])
    async def readyz(_: Request) -> Response:
        """Readiness: can we serve traffic right now (dependencies reachable)?"""
        if await store.ping():
            return JSONResponse({"status": "ready", "store": store.backend})
        return JSONResponse({"status": "not-ready", "store": store.backend}, status_code=503)

    @mcp.custom_route("/metrics", methods=["GET"])
    async def metrics(_: Request) -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return mcp
