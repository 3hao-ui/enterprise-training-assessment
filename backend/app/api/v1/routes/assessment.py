"""员工端考核路由"""

from fastapi import APIRouter, Depends, Query

from app.core.auth import get_current_web_user
from app.core.rate_limit import rate_limit
from app.models.assessment import (
    AssessmentAnswerCheckRequest,
    AssessmentSubmitRequest,
)
from app.models.common import ApiResponse
from app.services import assessment_service

router = APIRouter(prefix="/assessments", tags=["assessments"])


@router.get("/mine", response_model=ApiResponse)
async def my_assessments(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    user: dict = Depends(get_current_web_user),
):
    result = await assessment_service.list_my_assessments(user["id"], page, page_size)
    return ApiResponse.success(data=result.model_dump())


@router.get("/records/mine", response_model=ApiResponse)
async def my_records(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    user: dict = Depends(get_current_web_user),
):
    result = await assessment_service.list_records(page, page_size, user_id=user["id"])
    return ApiResponse.success(data=result.model_dump())


@router.get("/records/{record_id}/detail", response_model=ApiResponse)
async def my_record_detail(
    record_id: int,
    user: dict = Depends(get_current_web_user),
):
    result = await assessment_service.get_record_detail(record_id, user)
    return ApiResponse.success(data=result.model_dump())


@router.post(
    "/{assessment_id}/start",
    response_model=ApiResponse,
    dependencies=[Depends(rate_limit("llm", "rate_limit_llm_per_minute"))],
)
async def start_assessment(
    assessment_id: str,
    user: dict = Depends(get_current_web_user),
):
    result = await assessment_service.start_assessment(user, assessment_id)
    return ApiResponse.success(data=result.model_dump())


@router.post(
    "/{assessment_id}/start/async",
    response_model=ApiResponse,
    dependencies=[Depends(rate_limit("llm", "rate_limit_llm_per_minute"))],
)
async def start_assessment_async(
    assessment_id: str,
    user: dict = Depends(get_current_web_user),
):
    result = await assessment_service.start_assessment_async(user, assessment_id)
    return ApiResponse.success(data=result.model_dump())


@router.get("/{assessment_id}/start/tasks/{task_id}", response_model=ApiResponse)
async def get_assessment_start_task(
    assessment_id: str,
    task_id: str,
    user: dict = Depends(get_current_web_user),
):
    result = await assessment_service.get_assessment_start_task(user, assessment_id, task_id)
    return ApiResponse.success(data=result.model_dump())


@router.post("/{assessment_id}/answer", response_model=ApiResponse)
async def check_assessment_answer(
    assessment_id: str,
    req: AssessmentAnswerCheckRequest,
    user: dict = Depends(get_current_web_user),
):
    result = await assessment_service.check_answer(user, assessment_id, req)
    return ApiResponse.success(data=result.model_dump())


@router.post("/{assessment_id}/submit", response_model=ApiResponse)
async def submit_assessment(
    assessment_id: str,
    req: AssessmentSubmitRequest,
    user: dict = Depends(get_current_web_user),
):
    result = await assessment_service.submit_assessment(user, assessment_id, req)
    return ApiResponse.success(data=result.model_dump())
