"""Task storage.

* MemoryStore - default; state lives inside ONE process (lost on restart, not shared by replicas).
* RedisStore  - state lives outside the pod, so you can run N replicas and roll pods freely.

Switching between them is a pure configuration change (STORE_BACKEND), which is exactly
what the Kubernetes and production-readiness chapters exercise.
"""

from __future__ import annotations

import asyncio
import uuid
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field

Priority = Literal["low", "medium", "high"]
Status = Literal["open", "done"]


class Task(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    title: str
    priority: Priority = "medium"
    status: Status = "open"
    created_at: str = Field(
        default_factory=lambda: datetime.now(UTC).isoformat(timespec="microseconds")
    )


class TaskStore(ABC):
    backend: str

    @abstractmethod
    async def save(self, task: Task) -> Task: ...

    @abstractmethod
    async def get(self, task_id: str) -> Task | None: ...

    @abstractmethod
    async def list(self) -> list[Task]: ...

    @abstractmethod
    async def delete(self, task_id: str) -> bool: ...

    @abstractmethod
    async def ping(self) -> bool:
        """Used by the readiness probe: can we reach our dependencies?"""


class MemoryStore(TaskStore):
    backend = "memory"

    def __init__(self) -> None:
        self._tasks: dict[str, Task] = {}
        self._lock = asyncio.Lock()

    async def save(self, task: Task) -> Task:
        async with self._lock:
            self._tasks[task.id] = task
        return task

    async def get(self, task_id: str) -> Task | None:
        return self._tasks.get(task_id)

    async def list(self) -> list[Task]:
        return sorted(self._tasks.values(), key=lambda t: t.created_at)

    async def delete(self, task_id: str) -> bool:
        async with self._lock:
            return self._tasks.pop(task_id, None) is not None

    async def ping(self) -> bool:
        return True


class RedisStore(TaskStore):
    backend = "redis"
    _KEY = "taskboard:tasks"  # one Redis hash: field = task id, value = task JSON

    def __init__(self, url: str) -> None:
        from redis import asyncio as aioredis

        self._redis = aioredis.from_url(url, decode_responses=True, socket_timeout=2)

    async def save(self, task: Task) -> Task:
        await self._redis.hset(self._KEY, task.id, task.model_dump_json())
        return task

    async def get(self, task_id: str) -> Task | None:
        raw = await self._redis.hget(self._KEY, task_id)
        return Task.model_validate_json(raw) if raw else None

    async def list(self) -> list[Task]:
        raw = await self._redis.hvals(self._KEY)
        return sorted((Task.model_validate_json(r) for r in raw), key=lambda t: t.created_at)

    async def delete(self, task_id: str) -> bool:
        return bool(await self._redis.hdel(self._KEY, task_id))

    async def ping(self) -> bool:
        try:
            return bool(await self._redis.ping())
        except Exception:
            return False


def build_store(backend: str, redis_url: str) -> TaskStore:
    if backend == "redis":
        return RedisStore(redis_url)
    if backend == "memory":
        return MemoryStore()
    raise ValueError(f"Unknown STORE_BACKEND={backend!r} (expected 'memory' or 'redis')")
