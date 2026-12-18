"""出题结构化业务校验与自动重试单元测试"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.llm.quiz_chain import generate_quiz, validate_and_normalize_quiz
from app.models.quiz import Question, QuestionOption, QuizOutput


def _q(
    qid: str,
    qtype: str = "single",
    options=None,
    answer=None,
):
    if options is None:
        options = [
            QuestionOption(key="A", text="选项A"),
            QuestionOption(key="B", text="选项B"),
            QuestionOption(key="C", text="选项C"),
            QuestionOption(key="D", text="选项D"),
        ]
    if answer is None:
        answer = ["A"]
    return Question(
        id=qid,
        type=qtype,
        stem=f"题干 {qid}",
        options=options,
        answer=answer,
        explanation="解析",
        knowledge_point="知识点",
        difficulty="easy",
    )


class TestValidateAndNormalizeQuiz:
    def test_valid_quiz_passes_and_normalizes_judge_options(self):
        output = QuizOutput(
            title="测试",
            summary="摘要",
            questions=[
                _q("q1", "single", answer=["a"]),
                _q("q2", "multiple", answer=["A", "C"]),
                _q(
                    "q3",
                    "judge",
                    options=[QuestionOption(key="A", text="对"), QuestionOption(key="B", text="错")],
                    answer=["B"],
                ),
            ],
        )
        normalized, errors = validate_and_normalize_quiz(output, expected_count=3)
        assert errors == []
        assert normalized.questions[0].answer == ["A"]
        assert [o.text for o in normalized.questions[2].options] == ["正确", "错误"]

    def test_rejects_multiple_with_single_answer(self):
        output = QuizOutput(
            title="测试",
            summary="摘要",
            questions=[_q("q1", "multiple", answer=["A"])],
        )
        _, errors = validate_and_normalize_quiz(output, expected_count=1)
        assert any("多选题" in e for e in errors)

    def test_rejects_insufficient_question_count(self):
        output = QuizOutput(
            title="测试",
            summary="摘要",
            questions=[_q("q1")],
        )
        _, errors = validate_and_normalize_quiz(output, expected_count=3)
        assert any("题目数量不足" in e for e in errors)

    def test_trims_excess_questions(self):
        output = QuizOutput(
            title="测试",
            summary="摘要",
            questions=[_q("q1"), _q("q2"), _q("q3")],
        )
        normalized, errors = validate_and_normalize_quiz(output, expected_count=2)
        assert errors == []
        assert len(normalized.questions) == 2

    def test_requires_non_empty_source_quote_in_strict_mode(self):
        q_empty = _q("q1").model_copy(update={"source_quote": "   "})
        output = QuizOutput(title="测试", summary="摘要", questions=[q_empty])
        _, errors = validate_and_normalize_quiz(
            output, expected_count=1, require_source_quote=True
        )
        assert any("source_quote" in e for e in errors)

        q_ok = _q("q1").model_copy(update={"source_quote": "  客服工单需完整记录客户诉求  "})
        output_ok = QuizOutput(title="测试", summary="摘要", questions=[q_ok])
        normalized, errors_ok = validate_and_normalize_quiz(
            output_ok, expected_count=1, require_source_quote=True
        )
        assert errors_ok == []
        assert normalized.questions[0].source_quote == "客服工单需完整记录客户诉求"


@pytest.mark.asyncio
async def test_generate_quiz_retries_on_invalid_json_then_succeeds():
    bad_msg = MagicMock(content="not valid json")
    good_json = """
    {
      "title": "安全规范",
      "summary": "摘要",
      "questions": [
        {
          "id": "q1",
          "type": "single",
          "stem": "题干1",
          "options": [{"key": "A", "text": "1"}, {"key": "B", "text": "2"}],
          "answer": ["A"],
          "explanation": "解析1",
          "knowledge_point": "规范",
          "difficulty": "easy",
          "source_quote": "原文1"
        },
        {
          "id": "q2",
          "type": "judge",
          "stem": "题干2",
          "options": [{"key": "A", "text": "正确"}, {"key": "B", "text": "错误"}],
          "answer": ["B"],
          "explanation": "解析2",
          "knowledge_point": "规范",
          "difficulty": "easy",
          "source_quote": "原文2"
        },
        {
          "id": "q3",
          "type": "multiple",
          "stem": "题干3",
          "options": [
            {"key": "A", "text": "1"},
            {"key": "B", "text": "2"},
            {"key": "C", "text": "3"}
          ],
          "answer": ["A", "C"],
          "explanation": "解析3",
          "knowledge_point": "规范",
          "difficulty": "medium",
          "source_quote": "原文3"
        }
      ]
    }
    """
    good_msg = MagicMock(content=good_json)

    mock_chain = MagicMock()
    mock_chain.ainvoke = AsyncMock(side_effect=[bad_msg, good_msg])
    mock_prompt = MagicMock()
    mock_prompt.__or__ = MagicMock(return_value=mock_chain)

    with (
        patch("app.llm.quiz_chain.get_chat_model", return_value=MagicMock()),
        patch("app.llm.quiz_chain.ChatPromptTemplate") as mock_prompt_cls,
    ):
        mock_prompt_cls.from_messages.return_value = mock_prompt
        result = await generate_quiz(
            user_input="安全规范",
            question_count=3,
            difficulty="mixed",
            search_context="原文片段",
            strict_kb=True,
            max_retries=2,
        )
    assert len(result.questions) == 3
    assert result.questions[0].source_quote == "原文1"
    assert mock_chain.ainvoke.await_count == 2
