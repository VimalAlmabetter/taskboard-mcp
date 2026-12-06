# taskboard-mcp

A small, production-shaped **FastMCP 4.x** server used as the single sample project for the
study notes in the parent folder (`../00_Master_Index.md`). The same code and the same image
go from your laptop -> Docker -> kind (Kubernetes) -> Ingress -> GitHub Actions -> Argo CD.

## What it does

| MCP primitive | Name | Purpose |
|---|---|---|
| tool | `create_task`, `list_tasks`, `complete_task`, `delete_task` | CRUD on a task board |
| tool | `server_info` | shows version / pod name / backend: watch load balancing & rollouts |
| resource | `taskboard://summary` | Markdown summary of the board |
| prompt | `plan_my_day` | asks the LLM to plan the day from open tasks |

Operational HTTP routes (no auth, used by probes and Prometheus): `/healthz`, `/readyz`, `/metrics`.
MCP endpoint (Streamable HTTP, bearer-token protected when `MCP_API_TOKEN` is set): `/mcp`.

## Quick start

```bash
uv sync                                            # create .venv from uv.lock
uv run pytest -q                                   # 10 tests, in-memory, no network
MCP_API_TOKEN=dev-token uv run python -m taskboard_mcp      # http://localhost:8000/mcp
uv run python scripts/smoke_test.py --token dev-token       # real MCP client end-to-end
```

PowerShell: `$env:MCP_API_TOKEN="dev-token"; uv run python -m taskboard_mcp`

## Configuration (12-factor: env vars only)

| Variable | Default | Notes |
|---|---|---|
| `APP_ENV` | `local` | `prod` also masks error details sent to clients |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | |
| `LOG_LEVEL` / `LOG_FORMAT` | `INFO` / `json` | `text` for human-readable local logs |
| `STORE_BACKEND` | `memory` | `redis` for multi-replica deployments |
| `REDIS_URL` | `redis://localhost:6379/0` | |
| `MCP_API_TOKEN` | unset (auth off) | enables bearer-token auth on `/mcp` |
| `STATELESS_HTTP` | `true` | any replica can serve any request (needed behind a load balancer) |
| `GRACEFUL_TIMEOUT` | `20` | seconds to drain in-flight requests on SIGTERM |

## Layout

```
src/taskboard_mcp/      app code (server.py = tools/routes, app.py = ASGI app, __main__.py = uvicorn)
tests/                  pytest (in-memory MCP client + HTTP-level tests)
scripts/                smoke_test.py (used in every chapter), load_test.py (HPA lab)
Dockerfile              multi-stage uv build, non-root, read-only-rootfs ready
docker-compose.yml      app + redis
deploy/kind/            kind cluster config (1 control-plane + 2 workers, ports 80/443)
deploy/platform/        Traefik ingress controller Helm values
deploy/k8s/base/        Deployment, Service, ConfigMap, HPA, PDB, NetworkPolicy, Ingress, Redis
deploy/k8s/overlays/    local (hands-on) | dev (Argo auto-sync) | prod (Argo manual sync)
deploy/k8s/extras/      gateway-api, cert-manager (TLS), monitoring (ServiceMonitor + alerts)
deploy/argocd/          root-app.yaml (app-of-apps) + apps/ (AppProject, dev, prod)
.github/workflows/      ci.yml (test->build->scan->push->bump dev), promote.yml (PR to prod)
azure-pipelines/        Azure DevOps equivalent (reference only)
```

Replace `vimalalmabetter` everywhere before pushing to your own GitHub repo
(`grep -rl vimalalmabetter . | xargs sed -i 's/vimalalmabetter/<your-user>/g'`).
