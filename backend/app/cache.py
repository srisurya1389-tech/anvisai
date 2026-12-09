"""Shared cache backed by Redis when REDIS_URL is configured, with local TTL fallback."""
from __future__ import annotations

import json
import threading
import time
from typing import Any

from .config import get_settings
from .logging_config import get_logger

log = get_logger("cache")


def create_redis_client(url: str):
    import redis

    return redis.Redis.from_url(url, decode_responses=True, socket_connect_timeout=1.5, socket_timeout=1.5)


class SharedCache:
    def __init__(self, redis_client=None):
        self._redis = redis_client
        self._local: dict[str, tuple[float, str]] = {}
        self._lock = threading.Lock()

    def configure_from_env(self) -> None:
        url = get_settings().redis_url.strip()
        if not url:
            self._redis = None
            return
        try:
            client = create_redis_client(url)
            client.ping()
            self._redis = client
            log.info("Connected shared Redis cache")
        except Exception as exc:
            log.warning("Redis unavailable (%s); falling back to in-memory cache", type(exc).__name__)
            self._redis = None

    def set_client(self, client) -> None:
        self._redis = client

    @property
    def backend(self) -> str:
        return "redis" if self._redis is not None else "memory"

    def health(self) -> dict:
        if self._redis is None:
            configured = bool(get_settings().redis_url.strip())
            return {"ok": not configured, "backend": "memory", "configured": configured}
        try:
            self._redis.ping()
            return {"ok": True, "backend": "redis", "configured": True}
        except Exception as exc:
            return {"ok": False, "backend": "redis", "error": type(exc).__name__}

    def get_json(self, key: str) -> Any | None:
        if self._redis is not None:
            try:
                raw = self._redis.get(key)
                return json.loads(raw) if raw is not None else None
            except Exception as exc:
                log.warning("Redis get failed (%s)", type(exc).__name__)
        now = time.monotonic()
        with self._lock:
            entry = self._local.get(key)
            if not entry:
                return None
            exp, raw = entry
            if exp < now:
                del self._local[key]
                return None
            return json.loads(raw)

    def set_json(self, key: str, value: Any, ttl_seconds: int = 60) -> None:
        raw = json.dumps(value)
        if self._redis is not None:
            try:
                self._redis.setex(key, ttl_seconds, raw)
                return
            except Exception as exc:
                log.warning("Redis set failed (%s)", type(exc).__name__)
        with self._lock:
            self._local[key] = (time.monotonic() + ttl_seconds, raw)

    def delete(self, key: str) -> None:
        if self._redis is not None:
            try:
                self._redis.delete(key)
            except Exception:
                pass
        with self._lock:
            self._local.pop(key, None)


cache = SharedCache()
