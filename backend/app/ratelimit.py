"""Distributed sliding-window rate limiter (Redis ZSET when configured, in-memory fallback)."""
from __future__ import annotations

import threading
import time
import uuid
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from .config import get_settings
from .logging_config import get_logger

log = get_logger("ratelimit")


class RateLimiter:
    """Sliding-window limiter supporting Redis ZSETs or single-process in-memory deques."""

    def __init__(self):
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()
        self._redis = None

    def configure(self, redis_client=None) -> None:
        if redis_client is not None:
            self._redis = redis_client
            return
        url = get_settings().redis_url.strip()
        if not url:
            self._redis = None
            return
        try:
            from .cache import create_redis_client

            client = create_redis_client(url)
            client.ping()
            self._redis = client
            log.info("Configured Redis distributed rate limiter")
        except Exception as exc:
            log.warning("Redis rate limiter unavailable (%s); using in-memory fallback", type(exc).__name__)
            self._redis = None

    @property
    def backend(self) -> str:
        return "redis" if self._redis is not None else "memory"

    def hit(self, key: str, limit: int, window_seconds: int = 60) -> None:
        if self._redis is not None:
            try:
                self._hit_redis(key, limit, window_seconds)
                return
            except HTTPException:
                raise
            except Exception as exc:
                log.warning("Redis rate-limit fallback (%s)", type(exc).__name__)

        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > window_seconds:
                q.popleft()
            if len(q) >= limit:
                raise HTTPException(status_code=429, detail="Too many requests. Please wait and try again.")
            q.append(now)
            # Periodically prune stale keys to avoid unbounded memory growth
            if len(self._hits) > 1000:
                stale = [k for k, dq in self._hits.items() if not dq or now - dq[-1] > window_seconds]
                for k in stale:
                    del self._hits[k]

    def _hit_redis(self, key: str, limit: int, window_seconds: int) -> None:
        now_ms = int(time.time() * 1000)
        cutoff_ms = now_ms - (window_seconds * 1000)
        rkey = f"anvis:rl:{key}"
        member = f"{now_ms}:{uuid.uuid4().hex[:8]}"
        pipe = self._redis.pipeline()
        pipe.zremrangebyscore(rkey, 0, cutoff_ms)
        pipe.zcard(rkey)
        pipe.zadd(rkey, {member: now_ms})
        pipe.expire(rkey, window_seconds + 5)
        _, count, _, _ = pipe.execute()
        if int(count) >= limit:
            self._redis.zrem(rkey, member)
            raise HTTPException(status_code=429, detail="Too many requests. Please wait and try again.")

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
        if self._redis is not None:
            try:
                for k in self._redis.scan_iter("anvis:rl:*"):
                    self._redis.delete(k)
            except Exception:
                pass


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    """Resolve client IP safely without letting arbitrary X-Forwarded-For values spoof identity."""
    # Prefer Vercel's overwritten header or X-Real-IP; otherwise take the rightmost proxy hop or direct peer.
    vercel_ip = request.headers.get("X-Vercel-Forwarded-For", "").split(",")[0].strip()
    if vercel_ip:
        return vercel_ip
    real_ip = request.headers.get("X-Real-IP", "").strip()
    if real_ip:
        return real_ip
    direct_host = request.client.host if request.client else ""
    if direct_host in ("127.0.0.1", "::1", "testclient", "localhost"):
        return direct_host or "unknown"
    forwarded_hops = [h.strip() for h in request.headers.get("X-Forwarded-For", "").split(",") if h.strip()]
    if forwarded_hops:
        return forwarded_hops[-1]
    return direct_host or "unknown"
