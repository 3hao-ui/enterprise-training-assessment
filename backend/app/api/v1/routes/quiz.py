"""出题路由"""

from fastapi import APIRouter, Depends

from app.core.auth import get_current_user
from app.core.rate_limit import rate_limit
from app.models.common import ApiResponse
from app.models.quiz import QuizGenerateRequest
from app.services.quiz_service import (
    handle_quiz_generate,
    create_quiz_task,
    get_quiz_task_status,
)

router = APIRouter(prefix="/quiz", tags=["quiz"])


@router.post(
    "/generate",
    response_model=ApiResponse,
    dependencies=[Depends(rate_limit("llm", "rate_limit_llm_per_minute"))],
)
async def quiz_generate(
    req: QuizGenerateRequest,
    user_id: int = Depends(get_current_user),
):
    result = await handle_quiz_generate(req, user_id=user_id)
    return ApiResponse.success(data=result.model_dump())


@router.post(
    "/generate/async",
    response_model=ApiResponse,
    dependencies=[Depends(rate_limit("llm", "rate_limit_llm_per_minute"))],
)
async def quiz_generate_async(
    req: QuizGenerateRequest,
    user_id: int = Depends(get_current_user),
):
    """异步创建出题任务，立即返回 task_id"""
    result = await create_quiz_task(req, user_id=user_id)
    return ApiResponse.success(data=result.model_dump())


@router.get("/task/{task_id}", response_model=ApiResponse)
async def quiz_task_status(
    task_id: str,
    user_id: int = Depends(get_current_user),
):
    """轮询查询任务状态（校验归属人）"""
    result = await get_quiz_task_status(task_id, user_id=user_id)
    return ApiResponse.success(data=result.model_dump())
