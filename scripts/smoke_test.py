"""End-to-end smoke test using a real MCP client over Streamable HTTP.

Re-used in EVERY chapter so you always verify the same way:
    python scripts/smoke_test.py --url http://localhost:8000/mcp              # local / docker
    python scripts/smoke_test.py --url http://localhost:8080/mcp              # kubectl port-forward
    python scripts/smoke_test.py --url http://taskboard-dev.localtest.me/mcp  # through the ingress
Token: --token or env MCP_API_TOKEN. Exit code 0 = healthy, 1 = broken (CI friendly).
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys

from fastmcp import Client


async def run(url: str, token: str | None, calls: int) -> None:
    async with Client(url, auth=token, timeout=15) as client:
        tools = sorted(t.name for t in await client.list_tools())
        print(f"tools: {tools}")
        assert {"create_task", "list_tasks", "complete_task", "server_info"} <= set(tools)

        pods = set()
        for _ in range(calls):
            info = (await client.call_tool("server_info")).structured_content
            pods.add(info["pod"])
        print(f"server_info: {info}")
        print(f"answered by {len(pods)} distinct pod(s): {sorted(pods)}")

        task = (
            await client.call_tool("create_task", {"title": "smoke test", "priority": "high"})
        ).structured_content
        done = (await client.call_tool("complete_task", {"task_id": task["id"]})).structured_content
        assert done["status"] == "done", done
        await client.call_tool("delete_task", {"task_id": task["id"]})

        summary = await client.read_resource("taskboard://summary")
        print(summary[0].text.splitlines()[0])
        print("SMOKE TEST PASSED")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://localhost:8000/mcp")
    p.add_argument("--token", default=os.getenv("MCP_API_TOKEN"))
    p.add_argument(
        "--calls", type=int, default=10, help="server_info calls (to see load balancing)"
    )
    args = p.parse_args()
    try:
        asyncio.run(run(args.url, args.token, args.calls))
    except Exception as exc:  # noqa: BLE001 - we want a clean CI message
        print(f"SMOKE TEST FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
