"""Tiny concurrent load generator for the HPA lab (chapter 07).

    uv run python scripts/load_test.py --url http://taskboard-local.localtest.me/mcp \
        --token local-dev-token --clients 20 --seconds 120

Each client opens its own MCP session and hammers create_task/list_tasks.
Watch `kubectl get hpa -n taskboard-local -w` in another terminal.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import statistics
import time

from fastmcp import Client


async def worker(url: str, token: str | None, deadline: float, latencies: list, errors: list):
    async with Client(url, auth=token, timeout=30) as client:
        while time.monotonic() < deadline:
            start = time.perf_counter()
            try:
                await client.call_tool("create_task", {"title": "load", "priority": "low"})
                await client.call_tool("list_tasks", {"status": "open"})
                latencies.append(time.perf_counter() - start)
            except Exception as exc:  # noqa: BLE001
                errors.append(repr(exc))


async def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://localhost:8000/mcp")
    p.add_argument("--token", default=os.getenv("MCP_API_TOKEN"))
    p.add_argument("--clients", type=int, default=10)
    p.add_argument("--seconds", type=int, default=60)
    args = p.parse_args()

    latencies: list[float] = []
    errors: list[str] = []
    deadline = time.monotonic() + args.seconds
    print(f"{args.clients} clients for {args.seconds}s against {args.url} ...")
    await asyncio.gather(
        *(worker(args.url, args.token, deadline, latencies, errors) for _ in range(args.clients)),
        return_exceptions=True,
    )

    if latencies:
        q = [x * 1000 for x in statistics.quantiles(latencies, n=100)]
        print(f"iterations: {len(latencies)}  ({len(latencies) / args.seconds:.1f}/s)")
        print(f"latency p50={q[49]:.0f}ms p95={q[94]:.0f}ms max={max(latencies) * 1000:.0f}ms")
    print(f"errors: {len(errors)}" + (f"  e.g. {errors[0]}" if errors else ""))


if __name__ == "__main__":
    asyncio.run(main())
