"""`python -m taskboard_mcp` -> production-style uvicorn server."""

from __future__ import annotations

import sys

import uvicorn

from .config import Settings


def main() -> None:
    settings = Settings.from_env()

    # stdio mode: lets desktop MCP clients (Claude Desktop, VS Code) spawn the server locally
    if "--stdio" in sys.argv:
        from .server import create_server

        create_server(settings).run(transport="stdio", show_banner=False)
        return

    uvicorn.run(
        "taskboard_mcp.app:app",
        host=settings.host,
        port=settings.port,
        log_config=None,  # keep our JSON logging
        proxy_headers=True,  # trust X-Forwarded-* from the ingress controller
        forwarded_allow_ips="*",
        timeout_graceful_shutdown=settings.graceful_timeout,  # finish in-flight calls on SIGTERM
    )


if __name__ == "__main__":
    main()
