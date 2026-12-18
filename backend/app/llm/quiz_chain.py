"""出题 Chain（含结构化业务校验与自动纠错重试）"""

import json
import re

import structlog
from langchain_core.prompts import ChatPromptTemplate

from app.llm.langchain_factory import get_chat_model
from app.models.quiz import Question, QuestionOption, QuizOutput
from app.prompts.quiz_prompt import (
    KB_CONTEXT_TEMPLATE,
    QUIZ_HUMAN_PROMPT,
    QUIZ_SYSTEM_PROMPT,
    SEARCH_CONTEXT_TEMPLATE,
)

logger = structlog.get_logger()

JUDGE_OPTIONS = [
    QuestionOption(key="A", text="正确"),
    QuestionOption(key="B", text="错误"),
]


def _extract_json(text: str) -> dict:
    """从 LLM 输出中提取 JSON，兼容 markdown 代码块包裹"""
    match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    raw = match.group(1).strip() if match else text.strip()
    return json.loads(raw)


def validate_and_normalize_quiz(
    output: QuizOutput,
    expected_count: int,
    require_source_quote: bool = False,
) -> tuple[QuizOutput, list[str]]:
    """对模型输出执行业务规则校验并规范化选项，返回 (规范化结果, 错误列表)。"""
    errors: list[str] = []
    questions = list(output.questions)

    if len(questions) < expected_count:
        errors.append(f"题目数量不足：期望 {expected_count} 题，实际仅 {len(questions)} 题")
    elif len(questions) > expected_count:
        questions = questions[:expected_count]

    normalized_questions: list[Question] = []
    for idx, q in enumerate(questions, start=1):
        # 选项 key 去重并保序
        seen_keys: set[str] = set()
        dedup_options: list[QuestionOption] = []
        for opt in q.options:
            key = opt.key.strip().upper()
            if not key or key in seen_keys:
                continue
            seen_keys.add(key)
            dedup_options.append(QuestionOption(key=key, text=opt.text.strip()))

        answer = [a.strip().upper() for a in q.answer if a.strip()]

        if q.type == "judge":
            dedup_options = list(JUDGE_OPTIONS)
            if len(answer) != 1 or answer[0] not in {"A", "B"}:
                errors.append(f"第 {idx} 题（判断题）答案必须为 ['A'] 或 ['B']，当前为 {q.answer}")
        else:
            valid_keys = {opt.key for opt in dedup_options}
            if len(dedup_options) < 2:
                errors.append(f"第 {idx} 题有效选项少于 2 个")
            if not answer or any(a not in valid_keys for a in answer):
                errors.append(f"第 {idx} 题答案 {q.answer} 不在选项 {sorted(valid_keys)} 中")
            elif q.type == "single" and len(answer) != 1:
                errors.append(f"第 {idx} 题（单选题）只能有 1 个正确答案，当前为 {answer}")
            elif q.type == "multiple":
                if len(dedup_options) < 3:
                    errors.append(f"第 {idx} 题（多选题）至少需要 3 个选项")
                if len(set(answer)) < 2:
                    errors.append(f"第 {idx} 题（多选题）至少需要 2 个正确答案，当前为 {answer}")

        normalized_quote = (q.source_quote or "").strip()
        if require_source_quote and not normalized_quote:
            errors.append(f"第 {idx} 题缺少 source_quote（必须填写依据的培训资料原文短句）")

        normalized_questions.append(
            q.model_copy(
                update={
                    "options": dedup_options,
                    "answer": list(dict.fromkeys(answer)),
                    "source_quote": normalized_quote or None,
                }
            )
        )

    normalized = output.model_copy(update={"questions": normalized_questions})
    return normalized, errors


async def generate_quiz(
    user_input: str,
    question_count: int = 5,
    difficulty: str = "mixed",
    search_context: str = "",
    strict_kb: bool = False,
    max_retries: int = 2,
) -> QuizOutput:
    llm = get_chat_model(temperature=0.4)

    template = KB_CONTEXT_TEMPLATE if strict_kb else SEARCH_CONTEXT_TEMPLATE
    search_context_section = (
        template.format(search_context=search_context)
        if search_context
        else ""
    )

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", QUIZ_SYSTEM_PROMPT),
            ("human", QUIZ_HUMAN_PROMPT),
        ]
    )

    chain = prompt | llm
    last_error: Exception | None = None
    repair_note = ""

    for attempt in range(max_retries + 1):
        prompt_input = user_input if not repair_note else f"{user_input}\n\n[上次生成存在以下格式/规则错误，请严格修正后重新输出完整 JSON]\n{repair_note}"
        result = await chain.ainvoke(
            {
                "user_input": prompt_input,
                "question_count": question_count,
                "difficulty": difficulty,
                "search_context_section": search_context_section,
            }
        )

        content = result.content
        logger.debug(
            "llm_quiz_raw_response",
            attempt=attempt + 1,
            content_length=len(content) if content else 0,
            content_preview=content[:200] if content else "<empty>",
        )

        if not content:
            last_error = ValueError("LLM 返回内容为空")
            repair_note = "返回内容为空，请严格按 JSON 模板输出题目。"
            continue

        try:
            data = _extract_json(content)
            parsed = QuizOutput.model_validate(data)
            normalized, validation_errors = validate_and_normalize_quiz(
                parsed,
                question_count,
                require_source_quote=strict_kb and bool(search_context.strip()),
            )
            if not validation_errors:
                return normalized
            last_error = ValueError("; ".join(validation_errors))
            repair_note = "\n".join(f"- {err}" for err in validation_errors)
            logger.warning(
                "llm_quiz_validation_retry",
                attempt=attempt + 1,
                errors=validation_errors,
            )
        except Exception as exc:
            last_error = exc
            repair_note = f"JSON 或字段解析失败：{exc}"
            logger.warning(
                "llm_quiz_parse_retry",
                attempt=attempt + 1,
                error=str(exc),
            )

    assert last_error is not None
    raise last_error
