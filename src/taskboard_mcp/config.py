"""12-factor configuration: everything comes from environment variables.

The same image runs on your laptop, in docker-compose, in kind and in AKS.
Only the environment changes (ConfigMap / Secret / pipeline variables).
"""

from __future__ import annotations

import os
from dataclasses import dataclass


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_env: str  # local | dev | prod
    host: str
    port: int
    log_level: str
    log_format: str  # json | text
    store_backend: str  # memory | redis
    redis_url: str
    api_token: str | None  # when set, MCP requests need "Authorization: Bearer <token>"
    stateless_http: bool  # True = any replica can serve any request (needed behind a LB)
    graceful_timeout: int  # seconds uvicorn waits for in-flight requests on SIGTERM

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            app_env=os.getenv("APP_ENV", "local"),
            host=os.getenv("HOST", "0.0.0.0"),
            port=int(os.getenv("PORT", "8000")),
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
            log_format=os.getenv("LOG_FORMAT", "json"),
            store_backend=os.getenv("STORE_BACKEND", "memory"),
            redis_url=os.getenv("REDIS_URL", "redis://localhost:6379/0"),
            api_token=os.getenv("MCP_API_TOKEN") or None,
            stateless_http=_bool("STATELESS_HTTP", True),
            graceful_timeout=int(os.getenv("GRACEFUL_TIMEOUT", "20")),
        )
