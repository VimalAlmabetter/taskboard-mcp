"""ASGI entrypoint.

`app` is what uvicorn serves. Building it in its own module lets you run either
`python -m taskboard_mcp` (recommended, used by the Docker image) or
`uvicorn taskboard_mcp.app:app` (handy for --reload during development).
"""

from __future__ import annotations

from .config import Settings
from .logging_config import setup_logging
from .server import create_server


def build_app(settings: Settings | None = None):
    settings = settings or Settings.from_env()
    setup_logging(settings.log_level, settings.log_format)
    mcp = create_server(settings)
    # MCP endpoint = /mcp (Streamable HTTP). stateless_http=True means no in-memory
    # session affinity is needed, so a Service/Ingress can send each request to any pod.
    return mcp.http_app(path="/mcp", stateless_http=settings.stateless_http)


app = build_app()
