"""考核任务相关数据模型"""

from typing import Literal, Optional

from pydantic import BaseModel, Field


class AssessmentCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    doc_id: str = Field(min_length=1, max_length=64)
    question_count: int = Field(default=5, ge=3, le=10)
    difficulty: Literal["easy", "medium", "hard", "mixed"] = "mixed"
    pass_accuracy: float = Field(default=60.0, ge=0, le=100)
    deadline: Optional[str] = Field(default=None, description="ISO 格式截止时间，空表示不限")


class AssessmentUpdateRequest(BaseModel):
    status: Optional[Literal["open", "closed"]] = None
    deadline: Optional[str] = None


class AssessmentItem(BaseModel):
    assessment_id: str
    title: str
    doc_id: str
    doc_file_name: str = ""
    question_count: int
    difficulty: str
    pass_accuracy: float
    deadline: Optional[str] = None
    status: str
    created_at: str


class AssessmentList(BaseModel):
    items: list[AssessmentItem]
    total: int
    page: int
    page_size: int


class MyAssessmentItem(AssessmentItem):
    my_status: Literal["pending", "done", "expired"] = "pending"
    record_count: int = 0
    best_accuracy: Optional[float] = None


class MyAssessmentList(BaseModel):
    items: list[MyAssessmentItem]
    total: int
    page: int
    page_size: int


class PublicQuestion(BaseModel):
    """下发给考生的脱敏题目（不含 answer / explanation / source_quote）"""

    id: str
    type: Literal["single", "multiple", "judge"]
    stem: str
    options: list[dict]
    knowledge_point: str
    difficulty: str
    image_url: Optional[str] = None


class AssessmentStartResponse(BaseModel):
    assessment_id: str
    quiz_id: str
    title: str
    summary: str
    questions: list[PublicQuestion]
    pass_accuracy: float
    deadline: Optional[str] = None
    started_at: str = ""
    window_minutes: int = 30


class AssessmentStartTaskResponse(BaseModel):
    task_id: str


class AssessmentStartTaskStatusResponse(BaseModel):
    task_id: str
    status: Literal["pending", "running", "completed", "failed"]
    result: Optional[AssessmentStartResponse] = None
    error_message: Optional[str] = None


class AssessmentAnswerCheckRequest(BaseModel):
    quiz_id: str
    question_id: str
    selected_answers: list[str]


class AssessmentAnswerCheckResponse(BaseModel):
    question_id: str
    is_correct: bool
    correct_answers: list[str]
    explanation: str
    source_quote: Optional[str] = None


class AssessmentAnswerItem(BaseModel):
    question_id: str
    selected_answers: list[str]
    duration_ms: int = Field(ge=0)


class AssessmentSubmitRequest(BaseModel):
    quiz_id: str
    answers: list[AssessmentAnswerItem] = Field(min_length=1)


class AssessmentSubmitResponse(BaseModel):
    accuracy: float
    passed: bool
    report: dict


class AssessmentRecordItem(BaseModel):
    record_id: int
    assessment_id: str
    assessment_title: str = ""
    user_id: int
    username: str
    nickname: str
    department: str
    quiz_id: str
    accuracy: float
    passed: bool
    duration_seconds: int
    created_at: str


class AssessmentRecordList(BaseModel):
    items: list[AssessmentRecordItem]
    total: int
    page: int
    page_size: int


class AssessmentRecordsSummary(BaseModel):
    total_records: int
    unique_users: int
    passed_count: int
    pass_rate: float
    avg_accuracy: float
    avg_duration_seconds: int


class AssessmentRecordDetailResponse(BaseModel):
    record: AssessmentRecordItem
    questions: list
    answer_records: list
    report: Optional[dict] = None
