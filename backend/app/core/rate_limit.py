"""轻量级内存滑动窗口限流器，用于防护登录与 LLM/RAG 高成本接口。"""

from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.auth import decode_token
from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, RateLimitError


class SlidingWindowRateLimiter:
    """按 key 记录窗口内请求时间戳的内存限流器。"""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        if limit <= 0:
            return
        now = time.monotonic()
        cutoff = now - window_seconds
        bucket = self._buckets[key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            raise RateLimitError()
        bucket.append(now)

    def reset(self) -> None:
        self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter()


def _resolve_client_key(request: Request) -> str:
    """优先按已登录用户 ID 限流，未登录或无效 token 回退到客户端 IP。"""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
        try:
            payload = decode_token(token)
            if "user_id" in payload:
                return f"user:{payload['user_id']}"
        except AuthenticationError:
            pass
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    client_ip = forwarded or (request.client.host if request.client else "unknown")
    return f"ip:{client_ip}"


def rate_limit(scope: str, limit_attr: str, window_seconds: int = 60):
    """生成 FastAPI 路由限流依赖。"""

    async def _dependency(request: Request) -> None:
        settings = get_settings()
        if not settings.rate_limit_enabled:
            return
        limit = getattr(settings, limit_attr, 20)
        client_key = _resolve_client_key(request)
        rate_limiter.check(f"{scope}:{client_key}", limit=limit, window_seconds=window_seconds)

    return _dependency
