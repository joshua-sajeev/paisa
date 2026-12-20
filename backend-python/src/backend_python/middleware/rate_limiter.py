import asyncio
import time
from dataclasses import dataclass

from fastapi import Request

from backend_python.core.config import LOGIN_RATE_BURST, LOGIN_RATE_PER_MINUTE
from backend_python.errors.auth import RateLimitExceededError


@dataclass
class _Bucket:
    tokens: float
    last_refill: float


def get_client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip.strip()
    if request.client:
        return request.client.host
    return "unknown"


class LoginRateLimiter:
    def __init__(
        self,
        rate_per_minute: int = LOGIN_RATE_PER_MINUTE,
        burst: int = LOGIN_RATE_BURST,
    ) -> None:
        self._rate = rate_per_minute / 60.0
        self._burst = float(burst)
        self._buckets: dict[str, _Bucket] = {}
        self._lock = asyncio.Lock()

    async def check(self, ip: str) -> None:
        async with self._lock:
            now = time.monotonic()
            bucket = self._buckets.get(ip)
            if bucket is None:
                bucket = _Bucket(tokens=self._burst, last_refill=now)
                self._buckets[ip] = bucket
            else:
                elapsed = now - bucket.last_refill
                bucket.tokens = min(self._burst, bucket.tokens + elapsed * self._rate)
                bucket.last_refill = now

            if bucket.tokens < 1.0:
                raise RateLimitExceededError("Too many login attempts")
            bucket.tokens -= 1.0


rate_limiter = LoginRateLimiter()


async def require_login_rate_limit(request: Request) -> None:
    ip = get_client_ip(request)
    await rate_limiter.check(ip)
