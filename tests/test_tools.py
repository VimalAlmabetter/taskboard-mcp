"""Unit tests: talk to the server in-memory (no network, no Docker) with the FastMCP client."""

from __future__ import annotations

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from taskboard_mcp.config import Settings
from taskboard_mcp.server import create_server
from taskboard_mcp.store import MemoryStore


@pytest.fixture
def settings(monkeypatch) -> Settings:
    monkeypatch.delenv("MCP_API_TOKEN", raising=False)
    monkeypatch.setenv("APP_ENV", "test")
    return Settings.from_env()


@pytest.fixture
async def client(settings):
    async with Client(create_server(settings, MemoryStore())) as c:
        yield c


async def test_lists_expected_tools(client):
    names = {t.name for t in await client.list_tools()}
    assert names == {"create_task", "list_tasks", "complete_task", "delete_task", "server_info"}


async def test_task_lifecycle(client):
    created = (
        await client.call_tool("create_task", {"title": "write notes", "priority": "high"})
    ).structured_content
    assert created["status"] == "open" and created["priority"] == "high"

    done = (await client.call_tool("complete_task", {"task_id": created["id"]})).structured_content
    assert done["status"] == "done"

    open_tasks = (await client.call_tool("list_tasks", {"status": "open"})).data
    assert open_tasks == []

    await client.call_tool("delete_task", {"task_id": created["id"]})
    assert (await client.call_tool("list_tasks")).data == []


async def test_unknown_task_is_a_tool_error(client):
    with pytest.raises(ToolError, match="not found"):
        await client.call_tool("complete_task", {"task_id": "nope"})


async def test_input_validation_rejects_empty_title(client):
    with pytest.raises(ToolError):
        await client.call_tool("create_task", {"title": ""})


async def test_summary_resource_and_prompt(client):
    await client.call_tool("create_task", {"title": "a"})
    summary = await client.read_resource("taskboard://summary")
    assert "Taskboard (0/1 done)" in summary[0].text

    prompt = await client.get_prompt("plan_my_day", {"focus_hours": 4})
    assert "4 focus hours" in prompt.messages[0].content.text


async def test_server_info(client):
    info = (await client.call_tool("server_info")).data
    assert info["store_backend"] == "memory" and info["env"] == "test"
