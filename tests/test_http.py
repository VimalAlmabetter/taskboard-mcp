"""HTTP-level tests: probes, metrics and bearer-token auth on the real ASGI app."""

from __future__ import annotations

import pytest
from starlette.testclient import TestClient

from taskboard_mcp.app import build_app
from taskboard_mcp.config import Settings

MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
INIT = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "pytest", "version": "0"},
    },
}


@pytest.fixture
def http(monkeypatch):
    monkeypatch.setenv("MCP_API_TOKEN", "test-token")
    monkeypatch.setenv("LOG_FORMAT", "text")
    with TestClient(build_app(Settings.from_env())) as c:
        yield c


def test_probes_are_open_without_token(http):
    assert http.get("/healthz").json() == {"status": "ok"}
    assert http.get("/readyz").json()["status"] == "ready"


def test_metrics_endpoint(http):
    body = http.get("/metrics").text
    assert "taskboard_tool_calls_total" in body


def test_mcp_requires_token(http):
    assert http.post("/mcp", json=INIT, headers=MCP_HEADERS).status_code == 401


def test_mcp_accepts_valid_token(http):
    headers = {**MCP_HEADERS, "Authorization": "Bearer test-token"}
    assert http.post("/mcp", json=INIT, headers=headers).status_code == 200
