# syntax=docker/dockerfile:1.7
# =============================================================================
# taskboard-mcp image - multi-stage, uv-based, non-root, read-only-rootfs ready
#   build:  docker build -t taskboard-mcp:1.0.0 .
#   run:    docker run --rm -p 8000:8000 -e MCP_API_TOKEN=dev-token taskboard-mcp:1.0.0
# =============================================================================

# ---- Stage 0: grab the uv binary from its official image (no pip install uv) --
FROM ghcr.io/astral-sh/uv:0.13.7 AS uv

# ---- Stage 1: builder - resolves & installs deps into /app/.venv --------------
FROM python:3.12-slim AS builder
COPY --from=uv /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

WORKDIR /app

# 1) Dependencies first -> this layer is cached until pyproject.toml/uv.lock change
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

# 2) Then our source code (changes often, cheap layer)
COPY README.md ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable

# ---- Stage 2: runtime - only the venv, no compilers, no uv, no source tree ----
FROM python:3.12-slim AS runtime

ARG VERSION=dev
ARG GIT_SHA=unknown
LABEL org.opencontainers.image.title="taskboard-mcp" \
      org.opencontainers.image.description="FastMCP sample server for E2E deployment study" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.source="https://github.com/vimalalmabetter/taskboard-mcp"

# Pull in Debian security fixes newer than the base image's last build
RUN apt-get update && \
    apt-get install -y --no-install-recommends --only-upgrade \
        openssl libssl3t64 openssl-provider-legacy libzstd1 && \
    rm -rf /var/lib/apt/lists/*

# Fixed numeric UID/GID so Kubernetes `runAsNonRoot` can verify it
RUN groupadd --gid 10001 app && \
    useradd --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app

WORKDIR /app
COPY --from=builder --chown=10001:10001 /app/.venv /app/.venv

ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOST=0.0.0.0 \
    PORT=8000 \
    APP_VERSION=${VERSION} \
    FASTMCP_SHOW_SERVER_BANNER=false \
    FASTMCP_ENABLE_RICH_LOGGING=false

USER 10001
EXPOSE 8000

# Docker-level health check (Kubernetes ignores this and uses its own probes)
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"]

# Exec form => python is PID 1 and receives SIGTERM directly (graceful shutdown)
ENTRYPOINT ["python", "-m", "taskboard_mcp"]
