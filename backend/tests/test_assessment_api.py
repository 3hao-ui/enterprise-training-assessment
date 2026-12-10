"""考核任务 API 集成测试（大模型与数据库均 mock）"""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.auth import create_token
from app.main import app
from app.models.quiz import Question, QuestionOption
from app.llm.report_chain import ReportOutput

ADMIN = {
    "id": 2, "openid": None, "nickname": "培训管理员", "avatar_url": "", "total_xp": 0,
    "username": "admin", "role": "admin", "department": "", "status": 1,
}
EMP = {
    "id": 3, "openid": None, "nickname": "张三", "avatar_url": "", "total_xp": 0,
    "username": "emp001", "role": "employee", "department": "研发部", "status": 1,
}


def _header(user: dict) -> dict:
    return {"Authorization": f"Bearer {create_token(user_id=user['id'], openid='', role=user['role'])}"}


def _patch_current(user: dict):
    return patch(
        "app.core.auth.user_repository.get_user_by_id", new=AsyncMock(return_value=user)
    )


def _question():
    return Question(
        id="q1",
        type="single",
        stem="TCP 建立连接需要几次握手？",
        options=[QuestionOption(key="A", text="两次"), QuestionOption(key="B", text="三次")],
        answer=["B"],
        explanation="三次握手",
        knowledge_point="TCP",
        difficulty="easy",
    )


def _report_output():
    return ReportOutput(
        accuracy=100,
        mastered_points=["TCP"],
        weak_points=[],
        three_line_summary=["a", "b", "c"],
        advice=["d"],
        share_quote="e",
    )


@pytest.mark.asyncio
class TestAssessmentAdminAPI:
    async def test_create_requires_ready_doc(self):
        with _patch_current(ADMIN), patch(
            "app.services.assessment_service.knowledge_repository.get_document",
            new=AsyncMock(return_value={"doc_id": "doc_1", "status": "processing"}),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/api/v1/admin/assessments",
                    headers=_header(ADMIN),
                    json={"title": "TCP 考核", "doc_id": "doc_1"},
                )
        assert resp.status_code == 400
        assert "解析" in resp.json()["message"]

    async def test_create_success(self):
        with _patch_current(ADMIN), patch(
            "app.services.assessment_service.knowledge_repository.get_document",
            new=AsyncMock(return_value={"doc_id": "doc_1", "status": "ready"}),
        ), patch(
            "app.services.assessment_service.assessment_repository.create_assessment",
            new=AsyncMock(),
        ) as mock_create:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/api/v1/admin/assessments",
                    headers=_header(ADMIN),
                    json={"title": "TCP 考核", "doc_id": "doc_1", "pass_accuracy": 80},
                )
        assert resp.status_code == 200
        assert resp.json()["data"]["assessment_id"].startswith("asmt_")
        assert mock_create.call_args.kwargs["pass_accuracy"] == 80

    async def test_employee_cannot_create(self):
        with _patch_current(EMP):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/api/v1/admin/assessments",
                    headers=_header(EMP),
                    json={"title": "x", "doc_id": "doc_1"},
                )
        assert resp.status_code == 403


@pytest.mark.asyncio
class TestAssessmentEmployeeAPI:
    async def test_start_rejects_closed(self):
        with _patch_current(EMP), patch(
            "app.services.assessment_service.assessment_repository.get_assessment",
            new=AsyncMock(return_value={"assessment_id": "asmt_1", "status": "closed",
                                        "deadline": "", "title": "t", "doc_id": "d",
                                        "question_count": 5, "difficulty": "mixed",
                                        "pass_accuracy": 60.0, "doc_file_name": "",
                                        "created_at": ""}),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/api/v1/assessments/asmt_1/start", headers=_header(EMP)
                )
        assert resp.status_code == 400
        assert "关闭" in resp.json()["message"]

    async def test_start_rejects_expired(self):
        with _patch_current(EMP), patch(
            "app.services.assessment_service.assessment_repository.get_assessment",
            new=AsyncMock(return_value={"assessment_id": "asmt_1", "status": "open",
                                        "deadline": "2020-01-01 00:00:00", "title": "t",
                                        "doc_id": "d", "question_count": 5,
                                        "difficulty": "mixed", "pass_accuracy": 60.0,
                                        "doc_file_name": "", "created_at": ""}),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/api/v1/assessments/asmt_1/start", headers=_header(EMP)
                )
        assert resp.status_code == 400
        assert "截止" in resp.json()["message"]

    async def test_submit_grades_server_side(self):
        """正确率必须由服务端按标准答案判定，忽略客户端任何声明。"""
        questions = [_question()]
        with _patch_current(EMP), patch(
            "app.services.assessment_service.assessment_repository.get_assessment",
            new=AsyncMock(return_value={"assessment_id": "asmt_1", "status": "open",
                                        "deadline": "", "title": "TCP 考核",
                                        "pass_accuracy": 60.0}),
        ), patch(
            "app.services.assessment_service.quiz_repository.get_quiz_detail",
            new=AsyncMock(return_value={
                "quiz_id": "quiz_1", "title": "t", "summary": "s",
                "questions": [q.model_dump() for q in questions],
            }),
        ), patch(
            "app.services.assessment_service.generate_report",
            new=AsyncMock(return_value=_report_output()),
        ), patch(
            "app.services.assessment_service.quiz_repository.save_answer_record",
            new=AsyncMock(),
        ), patch(
            "app.services.assessment_service.quiz_repository.save_report",
            new=AsyncMock(),
        ), patch(
            "app.services.assessment_service.assessment_repository.add_record",
            new=AsyncMock(),
        ) as mock_record:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/api/v1/assessments/asmt_1/submit",
                    headers=_header(EMP),
                    json={
                        "quiz_id": "quiz_1",
                        "answers": [
                            {"question_id": "q1", "selected_answers": ["B"], "duration_ms": 5000}
                        ],
                    },
                )
        assert resp.status_code == 200
        body = resp.json()["data"]
        assert body["accuracy"] == 100
        assert body["passed"] is True
        assert mock_record.call_args.kwargs["duration_seconds"] == 5

    async def _submit_with_created_at(self, created_at: str):
        """以指定的会话创建时间提交一次全对的考核。"""
        add_record = AsyncMock()
        with _patch_current(EMP), patch(
            "app.services.assessment_service.assessment_repository.get_assessment",
            new=AsyncMock(return_value={"assessment_id": "asmt_1", "status": "open",
                                        "deadline": "", "title": "TCP 考核",
                                        "pass_accuracy": 60.0}),
        ), patch(
            "app.services.assessment_service.quiz_repository.get_quiz_detail",
            new=AsyncMock(return_value={
                "quiz_id": "quiz_1", "title": "t", "summary": "s",
                "questions": [q.model_dump() for q in [_question()]],
                "created_at": created_at,
            }),
        ), patch(
            "app.services.assessment_service.generate_report",
            new=AsyncMock(return_value=_report_output()),
        ), patch(
            "app.services.assessment_service.quiz_repository.save_answer_record",
            new=AsyncMock(),
        ), patch(
            "app.services.assessment_service.quiz_repository.save_report",
            new=AsyncMock(),
        ), patch(
            "app.services.assessment_service.assessment_repository.add_record", add_record
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/api/v1/assessments/asmt_1/submit",
                    headers=_header(EMP),
                    json={"quiz_id": "quiz_1",
                          "answers": [{"question_id": "q1", "selected_answers": ["B"],
                                       "duration_ms": 5000}]},
                )
        return resp.json(), add_record

    async def test_submit_rejected_after_answer_window(self):
        """超过作答窗口（默认 30 分钟）的提交必须被拒，且不得写入成绩。"""
        stale = (datetime.now() - timedelta(minutes=31)).strftime("%Y-%m-%d %H:%M:%S")
        body, add_record = await self._submit_with_created_at(stale)
        assert body["code"] != 0
        assert "30 分钟" in body["message"]
        add_record.assert_not_awaited()

    async def test_submit_within_answer_window(self):
        """窗口内的提交必须照常成功，防止把正常作答一起拦掉。"""
        fresh = (datetime.now() - timedelta(minutes=2)).strftime("%Y-%m-%d %H:%M:%S")
        body, add_record = await self._submit_with_created_at(fresh)
        assert body["code"] == 0
        add_record.assert_awaited()

    async def test_submit_wrong_answer_not_passed(self):
        questions = [_question()]
        with _patch_current(EMP), patch(
            "app.services.assessment_service.assessment_repository.get_assessment",
            new=AsyncMock(return_value={"assessment_id": "asmt_1", "status": "open",
                                        "deadline": "", "title": "TCP 考核",
                                        "pass_accuracy": 60.0}),
        ), patch(
            "app.services.assessment_service.quiz_repository.get_quiz_detail",
            new=AsyncMock(return_value={
                "quiz_id": "quiz_1", "title": "t", "summary": "s",
                "questions": [q.model_dump() for q in questions],
            }),
        ), patch(
            "app.services.assessment_service.generate_report",
            new=AsyncMock(return_value=_report_output()),
        ), patch(
            "app.services.assessment_service.quiz_repository.save_answer_record",
            new=AsyncMock(),
        ), patch(
            "app.services.assessment_service.quiz_repository.save_report",
            new=AsyncMock(),
        ), patch(
            "app.services.assessment_service.assessment_repository.add_record",
            new=AsyncMock(),
        ) as mock_record:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/api/v1/assessments/asmt_1/submit",
                    headers=_header(EMP),
                    json={
                        "quiz_id": "quiz_1",
                        "answers": [
                            {"question_id": "q1", "selected_answers": ["A"], "duration_ms": 1000}
                        ],
                    },
                )
        body = resp.json()["data"]
        assert body["accuracy"] == 0
        assert body["passed"] is False
        assert mock_record.call_args.kwargs["passed"] is False

    async def test_start_strips_answers_and_explanation(self):
        """开始考核下发的题目不得泄露 answer、explanation、source_quote。"""
        from app.models.quiz import QuizGenerateResponse

        q = _question().model_copy(update={"source_quote": "三次握手原文"})
        quiz_resp = QuizGenerateResponse(
            quiz_id="quiz_sec_1",
            title="TCP 考核",
            summary="摘要",
            questions=[q],
        )
        with _patch_current(EMP), patch(
            "app.services.assessment_service.assessment_repository.get_assessment",
            new=AsyncMock(return_value={
                "assessment_id": "asmt_1", "status": "open", "deadline": "",
                "title": "TCP 考核", "doc_id": "doc_1", "question_count": 3,
                "difficulty": "mixed", "pass_accuracy": 60.0, "created_by": 2,
            }),
        ), patch(
            "app.services.assessment_service.handle_quiz_generate",
            new=AsyncMock(return_value=quiz_resp),
        ) as mock_gen:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/api/v1/assessments/asmt_1/start", headers=_header(EMP)
                )
        assert resp.status_code == 200
        assert mock_gen.call_args.kwargs["strict_kb"] is True
        assert mock_gen.call_args.kwargs["assessment_id"] == "asmt_1"
        returned_q = resp.json()["data"]["questions"][0]
        assert "answer" not in returned_q
        assert "explanation" not in returned_q
        assert "source_quote" not in returned_q

    async def test_check_answer_server_side(self):
        """单题判分接口在服务端判定并返回解析与原文依据。"""
        q = _question().model_copy(update={"source_quote": "TCP 采用三次握手建立连接"})
        with _patch_current(EMP), patch(
            "app.services.assessment_service.assessment_repository.get_assessment",
            new=AsyncMock(return_value={"assessment_id": "asmt_1", "status": "open"}),
        ), patch(
            "app.services.assessment_service.quiz_repository.get_quiz_detail",
            new=AsyncMock(return_value={
                "quiz_id": "quiz_1",
                "assessment_id": "asmt_1",
                "questions": [q.model_dump()],
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/api/v1/assessments/asmt_1/answer",
                    headers=_header(EMP),
                    json={"quiz_id": "quiz_1", "question_id": "q1", "selected_answers": ["B"]},
                )
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["is_correct"] is True
        assert data["correct_answers"] == ["B"]
        assert data["source_quote"] == "TCP 采用三次握手建立连接"

    async def test_submit_rejects_duplicate_submission(self):
        """已交卷的 quiz_id 再次提交必须返回业务错误（400），不能撞唯一索引 500。"""
        with _patch_current(EMP), patch(
            "app.services.assessment_service.assessment_repository.get_assessment",
            new=AsyncMock(return_value={"assessment_id": "asmt_1", "status": "open", "pass_accuracy": 60.0}),
        ), patch(
            "app.services.assessment_service.quiz_repository.get_quiz_detail",
            new=AsyncMock(return_value={
                "quiz_id": "quiz_1",
                "assessment_id": "asmt_1",
                "questions": [_question().model_dump()],
                "answer_records": [{"question_id": "q1", "selected_answers": ["B"], "is_correct": True, "duration_ms": 1000}],
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/api/v1/assessments/asmt_1/submit",
                    headers=_header(EMP),
                    json={"quiz_id": "quiz_1", "answers": [{"question_id": "q1", "selected_answers": ["B"], "duration_ms": 1000}]},
                )
        assert resp.status_code == 400
        assert "重复提交" in resp.json()["message"]

    async def test_submit_rejects_mismatched_assessment(self):
        """拿其他考核或自由练习的 quiz_id 提交当前考核必须被拒。"""
        with _patch_current(EMP), patch(
            "app.services.assessment_service.assessment_repository.get_assessment",
            new=AsyncMock(return_value={"assessment_id": "asmt_1", "status": "open", "pass_accuracy": 60.0}),
        ), patch(
            "app.services.assessment_service.quiz_repository.get_quiz_detail",
            new=AsyncMock(return_value={
                "quiz_id": "quiz_other",
                "assessment_id": "asmt_other",
                "questions": [_question().model_dump()],
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/api/v1/assessments/asmt_1/submit",
                    headers=_header(EMP),
                    json={"quiz_id": "quiz_other", "answers": [{"question_id": "q1", "selected_answers": ["B"], "duration_ms": 1000}]},
                )
        assert resp.status_code == 400
        assert "不匹配" in resp.json()["message"]

    async def test_record_detail_rbac_and_csv_export(self):
        """员工不能越权查他人成绩明细；管理员可导出 CSV 并查看明细。"""
        other_record = {
            "record_id": 10, "assessment_id": "asmt_1", "assessment_title": "TCP 考核",
            "user_id": 999, "username": "other", "nickname": "李四", "department": "销售部",
            "quiz_id": "quiz_999", "accuracy": 80.0, "passed": True, "duration_seconds": 60,
            "created_at": "2026-12-01 10:00:00",
        }
        with _patch_current(EMP), patch(
            "app.services.assessment_service.assessment_repository.get_record_by_id",
            new=AsyncMock(return_value=other_record),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.get(
                    "/api/v1/assessments/records/10/detail", headers=_header(EMP)
                )
        assert resp.status_code == 403

        with _patch_current(ADMIN), patch(
            "app.services.assessment_service.assessment_repository.list_all_records_for_export",
            new=AsyncMock(return_value=[other_record]),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                csv_resp = await client.get(
                    "/api/v1/admin/records/export", headers=_header(ADMIN)
                )
        assert csv_resp.status_code == 200
        assert "text/csv" in csv_resp.headers["content-type"]
        assert "TCP 考核" in csv_resp.text

    async def test_submit_uses_fallback_report_when_llm_fails(self):
        """AI 复盘报告生成失败时，仍应使用确定性兜底报告保存成绩。"""
        questions = [_question()]
        with _patch_current(EMP), patch(
            "app.services.assessment_service.assessment_repository.get_assessment",
            new=AsyncMock(return_value={
                "assessment_id": "asmt_1", "status": "open", "deadline": "",
                "title": "TCP 考核", "pass_accuracy": 60.0,
            }),
        ), patch(
            "app.services.assessment_service.quiz_repository.get_quiz_detail",
            new=AsyncMock(return_value={
                "quiz_id": "quiz_1", "assessment_id": "asmt_1",
                "questions": [q.model_dump() for q in questions],
            }),
        ), patch(
            "app.services.assessment_service.generate_report",
            new=AsyncMock(side_effect=RuntimeError("deepseek timeout")),
        ), patch(
            "app.services.assessment_service.quiz_repository.save_answer_record",
            new=AsyncMock(),
        ), patch(
            "app.services.assessment_service.quiz_repository.save_report",
            new=AsyncMock(),
        ), patch(
            "app.services.assessment_service.assessment_repository.add_record",
            new=AsyncMock(),
        ) as mock_record:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/api/v1/assessments/asmt_1/submit",
                    headers=_header(EMP),
                    json={
                        "quiz_id": "quiz_1",
                        "answers": [{"question_id": "q1", "selected_answers": ["A"], "duration_ms": 2000}],
                    },
                )
        assert resp.status_code == 200
        body = resp.json()["data"]
        assert body["accuracy"] == 0
        assert "TCP" in body["report"]["weak_points"]
        mock_record.assert_awaited_once()

    async def test_async_start_and_poll_task(self):
        """网页端异步发起考核出题并轮询获取脱敏结果，跨用户轮询必须被拒。"""
        with _patch_current(EMP), patch(
            "app.services.assessment_service.assessment_repository.get_assessment",
            new=AsyncMock(return_value={
                "assessment_id": "asmt_1", "status": "open", "deadline": "",
                "title": "TCP 考核", "doc_id": "doc_1", "question_count": 5,
                "difficulty": "mixed", "pass_accuracy": 60.0, "created_by": 2,
            }),
        ), patch(
            "app.services.assessment_service.task_repository.create_task",
            new=AsyncMock(),
        ), patch(
            "app.services.assessment_service.asyncio.create_task"
        ) as mock_bg:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/api/v1/assessments/asmt_1/start/async", headers=_header(EMP)
                )
        assert resp.status_code == 200
        task_id = resp.json()["data"]["task_id"]
        assert task_id.startswith("task_")
        mock_bg.call_args[0][0].close()

        with _patch_current(EMP), patch(
            "app.services.assessment_service.task_repository.get_task",
            new=AsyncMock(return_value={
                "task_id": task_id,
                "user_id": 999,
                "status": "completed",
                "result_json": None,
                "error_message": None,
            }),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                poll_resp = await client.get(
                    f"/api/v1/assessments/asmt_1/start/tasks/{task_id}",
                    headers=_header(EMP),
                )
        assert poll_resp.status_code == 403

    async def test_admin_dashboard_and_records_summary(self):
        with _patch_current(ADMIN), patch(
            "app.services.assessment_service.assessment_repository.get_dashboard_overview",
            new=AsyncMock(return_value={
                "total_employees": 12, "active_employees": 10, "ready_documents": 4,
                "total_assessments": 3, "open_assessments": 2, "total_records": 20,
                "pass_rate": 85.0, "avg_accuracy": 82.5, "recent_assessments": [],
            }),
        ), patch(
            "app.services.assessment_service.assessment_repository.get_records_summary",
            new=AsyncMock(return_value={
                "total_records": 20, "unique_users": 10, "passed_count": 17,
                "pass_rate": 85.0, "avg_accuracy": 82.5, "avg_duration_seconds": 120,
            }),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                dash = await client.get("/api/v1/admin/dashboard", headers=_header(ADMIN))
                summ = await client.get("/api/v1/admin/records/summary", headers=_header(ADMIN))
        assert dash.status_code == 200
        assert dash.json()["data"]["active_employees"] == 10
        assert summ.status_code == 200
        assert summ.json()["data"]["unique_users"] == 10

    async def test_batch_create_employees(self):
        with _patch_current(ADMIN), patch(
            "app.services.user_service.user_repository.find_user_by_username",
            new=AsyncMock(side_effect=[None, {"id": 88}]),
        ), patch(
            "app.services.user_service.user_repository.create_web_user",
            new=AsyncMock(return_value={
                "id": 10, "username": "u1", "nickname": "王五",
                "department": "研发部", "role": "employee", "status": 1, "total_xp": 0,
            }),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/api/v1/admin/employees/batch",
                    headers=_header(ADMIN),
                    json={
                        "employees": [
                            {"username": "u1", "password": "pass123456", "nickname": "王五", "department": "研发部"},
                            {"username": "u2", "password": "pass123456", "nickname": "重复", "department": "研发部"},
                        ]
                    },
                )
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["created_count"] == 1
        assert data["skipped_count"] == 1
