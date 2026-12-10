"""考核任务服务"""

from __future__ import annotations

import asyncio
import csv
import io
import uuid
from datetime import datetime, timedelta
from typing import Optional

import structlog

from app.core.config import get_settings
from app.core.exceptions import BusinessError, PermissionDeniedError
from app.llm.report_chain import generate_report
from app.models.assessment import (
    AssessmentAnswerCheckRequest,
    AssessmentAnswerCheckResponse,
    AssessmentCreateRequest,
    AssessmentItem,
    AssessmentList,
    AssessmentRecordDetailResponse,
    AssessmentRecordItem,
    AssessmentRecordList,
    AssessmentRecordsSummary,
    AssessmentStartResponse,
    AssessmentStartTaskResponse,
    AssessmentStartTaskStatusResponse,
    AssessmentSubmitRequest,
    AssessmentSubmitResponse,
    AssessmentUpdateRequest,
    MyAssessmentItem,
    MyAssessmentList,
    PublicQuestion,
)
from app.models.quiz import AnswerRecord, Question, QuizGenerateRequest
from app.models.report import ReportOutput
from app.repositories import (
    assessment_repository,
    knowledge_repository,
    quiz_repository,
    task_repository,
)
from app.services.quiz_service import handle_quiz_generate
from app.services.scoring_service import compute_score_summary
from app.utils.id_generator import gen_assessment_id

logger = structlog.get_logger()


def _parse_deadline(raw: Optional[str]) -> Optional[datetime]:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        raise BusinessError("截止时间格式不正确，应为 ISO 格式如 2026-12-31T18:00:00")


def _is_expired(item: dict) -> bool:
    return bool(item["deadline"]) and datetime.now() > datetime.strptime(
        item["deadline"], "%Y-%m-%d %H:%M:%S"
    )


def _parse_session_start(raw: Optional[str]) -> Optional[datetime]:
    """解析 quiz_sessions.created_at；解析失败时返回 None 放行，
    不能因为时间格式问题把正常提交卡死。"""
    if not raw:
        return None
    try:
        return datetime.strptime(raw, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        logger.warning("session_start_unparsable", raw=raw)
        return None


def _to_public_questions(questions: list[Question]) -> list[PublicQuestion]:
    """剔除标准答案、讲解与原文溯源，避免发给考生前端泄露答案。"""
    return [
        PublicQuestion(
            id=q.id,
            type=q.type,
            stem=q.stem,
            options=[opt.model_dump() for opt in q.options],
            knowledge_point=q.knowledge_point,
            difficulty=q.difficulty,
            image_url=q.image_url,
        )
        for q in questions
    ]


def _validate_assessment_open(assessment: Optional[dict]) -> dict:
    if assessment is None:
        raise BusinessError("考核任务不存在")
    if assessment["status"] != "open":
        raise BusinessError("考核已关闭")
    if _is_expired(assessment):
        raise BusinessError("考核已截止")
    return assessment


def _validate_session_ownership(
    detail: Optional[dict], assessment_id: str, check_window: bool = True
) -> dict:
    if detail is None:
        raise BusinessError("答题会话不存在")
    session_assessment_id = detail.get("assessment_id")
    if session_assessment_id and session_assessment_id != assessment_id:
        raise BusinessError("答题会话与当前考核不匹配")
    if detail.get("answer_records") is not None:
        raise BusinessError("本次考核已提交，请勿重复提交")

    if check_window:
        window = get_settings().assessment_window_minutes
        started_at = _parse_session_start(detail.get("created_at"))
        if started_at and datetime.now() - started_at > timedelta(minutes=window):
            raise BusinessError(f"作答已超过 {window} 分钟，本次提交无效，请重新参加考核")
    return detail


def _build_fallback_report(
    questions: list[Question], graded: list[AnswerRecord], summary: dict
) -> ReportOutput:
    """AI 复盘报告生成失败时的确定性兜底报告，确保交卷成绩不丢失。"""
    q_map = {q.id: q for q in questions}
    mastered: list[str] = []
    weak: list[str] = []
    for rec in graded:
        q = q_map.get(rec.question_id)
        if not q:
            continue
        if rec.is_correct and q.knowledge_point not in mastered:
            mastered.append(q.knowledge_point)
        elif not rec.is_correct and q.knowledge_point not in weak:
            weak.append(q.knowledge_point)
    accuracy = summary["accuracy"]
    return ReportOutput(
        accuracy=accuracy,
        mastered_points=mastered,
        weak_points=weak,
        three_line_summary=[
            f"本次共作答 {summary['total']} 题，答对 {summary['correct']} 题，正确率 {accuracy}%。",
            f"薄弱知识点集中在：{'、'.join(weak)}。" if weak else "本次覆盖的知识点均已掌握。",
            "建议结合错题解析与原培训资料复习巩固。",
        ],
        advice=[
            f"重点复盘薄弱点：{'、'.join(weak)}" if weak else "保持当前节奏，继续深化实战应用。",
            "可点击成绩详情回看每道题的解析与培训资料原文依据。",
        ],
        share_quote="学以致用，每次复盘都是确定性的进步。",
    )


async def create_assessment(admin: dict, req: AssessmentCreateRequest) -> dict:
    doc = await knowledge_repository.get_document(req.doc_id, admin["id"])
    if doc is None:
        raise BusinessError("培训资料不存在")
    if doc["status"] != "ready":
        raise BusinessError("培训资料尚未解析完成，请稍后再发布")

    assessment_id = gen_assessment_id()
    await assessment_repository.create_assessment(
        assessment_id=assessment_id,
        title=req.title,
        doc_id=req.doc_id,
        question_count=req.question_count,
        difficulty=req.difficulty,
        pass_accuracy=req.pass_accuracy,
        deadline=_parse_deadline(req.deadline),
        created_by=admin["id"],
    )
    logger.info("assessment_created", assessment_id=assessment_id, by=admin["id"])
    return {"assessment_id": assessment_id}


async def list_assessments(page: int, page_size: int, status: str) -> AssessmentList:
    items, total = await assessment_repository.list_assessments(page, page_size, status)
    return AssessmentList(
        items=[AssessmentItem(**i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )


async def update_assessment(assessment_id: str, req: AssessmentUpdateRequest) -> None:
    existing = await assessment_repository.get_assessment(assessment_id)
    if existing is None:
        raise BusinessError("考核任务不存在")
    await assessment_repository.update_assessment(
        assessment_id,
        status=req.status,
        deadline=_parse_deadline(req.deadline) if req.deadline is not None else None,
    )


async def list_my_assessments(user_id: int, page: int, page_size: int) -> MyAssessmentList:
    items, total = await assessment_repository.list_my_assessments(user_id, page, page_size)
    result = []
    for item in items:
        if item["record_count"] > 0:
            my_status = "done"
        elif item["status"] != "open" or _is_expired(item):
            my_status = "expired"
        else:
            my_status = "pending"
        result.append(MyAssessmentItem(**item, my_status=my_status))
    return MyAssessmentList(items=result, total=total, page=page, page_size=page_size)


async def start_assessment(user: dict, assessment_id: str) -> AssessmentStartResponse:
    assessment = _validate_assessment_open(
        await assessment_repository.get_assessment(assessment_id)
    )

    quiz = await handle_quiz_generate(
        QuizGenerateRequest(
            user_input=assessment["title"],
            question_count=assessment["question_count"],
            difficulty=assessment["difficulty"],
            doc_id=assessment["doc_id"],
            generate_images=False,
        ),
        user_id=user["id"],
        doc_owner_id=assessment.get("created_by"),
        assessment_id=assessment_id,
        strict_kb=True,
    )
    window = get_settings().assessment_window_minutes
    return AssessmentStartResponse(
        assessment_id=assessment_id,
        quiz_id=quiz.quiz_id,
        title=quiz.title,
        summary=quiz.summary,
        questions=_to_public_questions(quiz.questions),
        pass_accuracy=assessment["pass_accuracy"],
        deadline=assessment["deadline"] or None,
        started_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        window_minutes=window,
    )


async def start_assessment_async(user: dict, assessment_id: str) -> AssessmentStartTaskResponse:
    """异步启动考核出题任务，立即返回 task_id，避免 Nginx 长连接超时。"""
    assessment = _validate_assessment_open(
        await assessment_repository.get_assessment(assessment_id)
    )
    task_id = f"task_{uuid.uuid4().hex[:12]}"
    await task_repository.create_task(
        task_id=task_id,
        user_id=user["id"],
        user_input=assessment["title"],
        question_count=assessment["question_count"],
        difficulty=assessment["difficulty"],
    )
    asyncio.create_task(_run_assessment_start_task(task_id, user, assessment_id))
    return AssessmentStartTaskResponse(task_id=task_id)


async def _run_assessment_start_task(
    task_id: str, user: dict, assessment_id: str
) -> None:
    try:
        await task_repository.update_task_status(task_id, "running")
        result = await start_assessment(user, assessment_id)
        await task_repository.update_task_status(
            task_id, "completed", result_json=result.model_dump()
        )
    except Exception as exc:
        logger.error(
            "assessment_start_task_failed",
            task_id=task_id,
            assessment_id=assessment_id,
            error=str(exc),
        )
        await task_repository.update_task_status(
            task_id, "failed", error_message=str(exc)[:500]
        )


async def get_assessment_start_task(
    user: dict, assessment_id: str, task_id: str
) -> AssessmentStartTaskStatusResponse:
    row = await task_repository.get_task(task_id)
    if row is None:
        raise BusinessError("出题任务不存在")
    if row.get("user_id") is not None and row["user_id"] != user["id"]:
        raise PermissionDeniedError("无权查看该出题任务")

    result = None
    if row["status"] == "completed" and row.get("result_json"):
        result = AssessmentStartResponse.model_validate(row["result_json"])
        if result.assessment_id != assessment_id:
            raise PermissionDeniedError("任务与当前考核不匹配")

    return AssessmentStartTaskStatusResponse(
        task_id=row["task_id"],
        status=row["status"],
        result=result,
        error_message=row.get("error_message"),
    )


async def check_answer(
    user: dict, assessment_id: str, req: AssessmentAnswerCheckRequest
) -> AssessmentAnswerCheckResponse:
    """单题服务端即时判分：校验会话归属与作答窗口，并返回解析与原文溯源。"""
    assessment = await assessment_repository.get_assessment(assessment_id)
    if assessment is None:
        raise BusinessError("考核任务不存在")

    detail = _validate_session_ownership(
        await quiz_repository.get_quiz_detail(req.quiz_id, user["id"]),
        assessment_id,
        check_window=True,
    )
    questions = [Question(**q) for q in detail["questions"]]
    target = next((q for q in questions if q.id == req.question_id), None)
    if target is None:
        raise BusinessError("题目不存在")

    selected = sorted(a.strip().upper() for a in req.selected_answers if a.strip())
    expected = sorted(a.strip().upper() for a in target.answer if a.strip())
    return AssessmentAnswerCheckResponse(
        question_id=target.id,
        is_correct=selected == expected,
        correct_answers=target.answer,
        explanation=target.explanation,
        source_quote=target.source_quote,
    )


async def submit_assessment(
    user: dict, assessment_id: str, req: AssessmentSubmitRequest
) -> AssessmentSubmitResponse:
    assessment = await assessment_repository.get_assessment(assessment_id)
    if assessment is None:
        raise BusinessError("考核任务不存在")

    detail = _validate_session_ownership(
        await quiz_repository.get_quiz_detail(req.quiz_id, user["id"]),
        assessment_id,
        check_window=True,
    )

    questions = [Question(**q) for q in detail["questions"]]
    answers = {a.question_id: a for a in req.answers}

    graded: list[AnswerRecord] = []
    for question in questions:
        submitted = answers.get(question.id)
        selected = sorted(submitted.selected_answers) if submitted else []
        graded.append(
            AnswerRecord(
                question_id=question.id,
                selected_answers=selected,
                is_correct=selected == sorted(question.answer),
                duration_ms=submitted.duration_ms if submitted else 0,
            )
        )

    summary = compute_score_summary(graded)
    passed = summary["accuracy"] >= assessment["pass_accuracy"]
    duration_seconds = sum(r.duration_ms for r in graded) // 1000

    try:
        report_output = await generate_report(
            topic=assessment["title"],
            questions=questions,
            answer_records=graded,
            score_summary=summary,
        )
    except Exception as exc:
        logger.warning(
            "assessment_report_fallback",
            assessment_id=assessment_id,
            quiz_id=req.quiz_id,
            error=str(exc),
        )
        report_output = _build_fallback_report(questions, graded, summary)

    await quiz_repository.save_answer_record(
        quiz_id=req.quiz_id,
        user_id=user["id"],
        records_json=[r.model_dump() for r in graded],
        total_questions=summary["total"],
        correct_count=summary["correct"],
        accuracy=summary["accuracy"],
    )
    await quiz_repository.save_report(
        quiz_id=req.quiz_id,
        user_id=user["id"],
        report_json=report_output.model_dump(),
    )
    await assessment_repository.add_record(
        assessment_id=assessment_id,
        user_id=user["id"],
        quiz_id=req.quiz_id,
        accuracy=summary["accuracy"],
        passed=passed,
        duration_seconds=duration_seconds,
    )
    logger.info(
        "assessment_submitted",
        assessment_id=assessment_id,
        user_id=user["id"],
        accuracy=summary["accuracy"],
        passed=passed,
    )
    return AssessmentSubmitResponse(
        accuracy=summary["accuracy"],
        passed=passed,
        report=report_output.model_dump(),
    )


async def list_records(
    page: int, page_size: int, assessment_id: str = "", user_id: Optional[int] = None
) -> AssessmentRecordList:
    items, total = await assessment_repository.list_records(
        page, page_size, assessment_id, user_id
    )
    return AssessmentRecordList(
        items=[AssessmentRecordItem(**i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )


async def get_records_summary(
    assessment_id: str = "", user_id: Optional[int] = None
) -> AssessmentRecordsSummary:
    data = await assessment_repository.get_records_summary(assessment_id, user_id)
    return AssessmentRecordsSummary(**data)


async def get_record_detail(record_id: int, requester: dict) -> AssessmentRecordDetailResponse:
    """获取单条成绩记录的完整答题明细与 AI 复盘报告（管理员查全部，员工仅查本人）。"""
    record = await assessment_repository.get_record_by_id(record_id)
    if record is None:
        raise BusinessError("成绩记录不存在")
    if requester.get("role") != "admin" and record["user_id"] != requester["id"]:
        raise PermissionDeniedError("无权查看他人成绩明细")

    detail = await quiz_repository.get_quiz_detail_by_id(record["quiz_id"])
    if detail is None:
        raise BusinessError("答题会话详情不存在")

    return AssessmentRecordDetailResponse(
        record=AssessmentRecordItem(**record),
        questions=detail.get("questions") or [],
        answer_records=detail.get("answer_records") or [],
        report=detail.get("report"),
    )


async def export_records_csv(
    assessment_id: str = "", user_id: Optional[int] = None
) -> str:
    """导出成绩列表为 UTF-8 BOM CSV 字符串（Excel 可直接正常打开中文）。"""
    rows = await assessment_repository.list_all_records_for_export(
        assessment_id=assessment_id, user_id=user_id
    )
    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(
        ["记录ID", "考核名称", "用户名", "姓名", "部门", "正确率(%)", "是否通过", "用时(秒)", "提交时间"]
    )
    for r in rows:
        writer.writerow(
            [
                r["record_id"],
                r["assessment_title"],
                r["username"],
                r["nickname"],
                r["department"],
                r["accuracy"],
                "通过" if r["passed"] else "未通过",
                r["duration_seconds"],
                r["created_at"],
            ]
        )
    return buf.getvalue()


async def get_dashboard_overview() -> dict:
    return await assessment_repository.get_dashboard_overview()
