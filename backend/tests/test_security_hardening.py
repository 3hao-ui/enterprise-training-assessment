"""安全加固测试：停用账号拦截、任务越权、限流器"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.auth import create_token, get_current_user
from app.core.exceptions import AuthenticationError, RateLimitError
from app.core.rate_limit import SlidingWindowRateLimiter
from app.main import app


class TestRateLimiter:
    def test_blocks_over_limit_and_resets(self):
        limiter = SlidingWindowRateLimiter()
        limiter.check("k1", limit=2, window_seconds=60)
        limiter.check("k1", limit=2, window_seconds=60)
        with pytest.raises(RateLimitError):
            limiter.check("k1", limit=2, window_seconds=60)
        limiter.reset()
        limiter.check("k1", limit=2, window_seconds=60)


@pytest.mark.asyncio
class TestSecurityHardening:
    async def test_disabled_user_blocked_by_get_current_user(self):
        token = create_token(user_id=7, openid="wx_7")
        req = MagicMock()
        req.headers = {"Authorization": f"Bearer {token}"}
        with patch(
            "app.core.auth.user_repository.get_user_by_id",
            new=AsyncMock(return_value={"id": 7, "status": 0}),
        ):
            with pytest.raises(AuthenticationError, match="停用"):
                await get_current_user(req)

    async def test_quiz_task_rejects_cross_user_access(self):
        token = create_token(user_id=10, openid="wx_10")
        with patch(
            "app.services.quiz_service.task_repository.get_task",
            new=AsyncMock(
                return_value={
                    "task_id": "task_1",
                    "user_id": 99,
                    "status": "completed",
                    "result_json": None,
                    "error_message": None,
                }
            ),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.get(
                    "/api/v1/quiz/task/task_1",
                    headers={"Authorization": f"Bearer {token}"},
                )
        assert resp.status_code == 403
        assert resp.json()["code"] == 4030
