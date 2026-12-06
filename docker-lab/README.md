# docker-lab: reference solutions for lesson 2.6

These Dockerfiles show how the project's real `Dockerfile` evolved. Write each iteration yourself first, then compare with these.

| File | Iteration | Main idea |
|---|---|---|
| `Dockerfile.v1-naive` | 1 | It works, but it's big, slow to rebuild, unpinned, runs as root, and ignores SIGTERM |
| `Dockerfile.v2-cache` | 2 | Slim base, `uv.lock` for exact dependencies, cache-friendly layer order, exec-form CMD |
| `Dockerfile.v3-multistage` | 3 | Build stage + clean runtime stage; only the virtualenv ships |
| `../Dockerfile` | 4 (final) | Non-root user, cache mounts, HEALTHCHECK, labels, build args |

Build any of them from the `taskboard-mcp/` folder:

```bash
docker build -f docker-lab/Dockerfile.v2-cache -t taskboard-mcp:v2 .
```

Compare their sizes:

```bash
docker images taskboard-mcp
```
