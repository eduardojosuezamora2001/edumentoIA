import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Option(Input):
    id: str = Field(min_length=1, max_length=40)
    text: str = Field(min_length=1, max_length=2000)


class QuestionMedia(Input):
    id: uuid.UUID
    kind: Literal["image", "video", "audio"]
    label: str = Field(min_length=1, max_length=200)
    play_limit: int = Field(default=3, ge=1, le=100)


class MatchingOrder(Input):
    categories: list[str] = Field(max_length=30)
    options: list[str] = Field(max_length=30)


class QuestionIn(Input):
    media: list[QuestionMedia] = Field(default_factory=list, max_length=10)
    kind: Literal["single", "multiple", "matching", "short", "essay"]
    prompt: str = Field(min_length=2, max_length=10000)
    options: list[Option] = Field(default_factory=list, max_length=30)
    expected: list[str] = Field(default_factory=list, max_length=30)
    pairs: dict[str, str] = Field(default_factory=dict, max_length=30)
    matching_order: MatchingOrder | None = None
    points: Decimal = Field(gt=0, le=1000, max_digits=8, decimal_places=2)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    subject_id: uuid.UUID
    objectives: list[str] = Field(default_factory=list, max_length=30)
    feedback: str = Field(default="", max_length=5000)
    state: Literal["draft", "approved", "archived"] = "draft"
    generation_job_id: uuid.UUID | None = None
    generation_index: int | None = Field(default=None, ge=0, le=4)

    @model_validator(mode="after")
    def valid_answer(self):
        if (self.generation_job_id is None) != (self.generation_index is None):
            raise ValueError("Generation job and item index must be supplied together")
        ids = [option.id for option in self.options]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate option identifiers")
        if self.kind in ("single", "multiple"):
            if (
                len(ids) < 2
                or not self.expected
                or not set(self.expected).issubset(ids)
            ):
                raise ValueError("Choices require valid expected answers")
            if len(set(self.expected)) != len(self.expected) or (
                self.kind == "single" and len(self.expected) != 1
            ):
                raise ValueError("Invalid choice answer")
        elif self.kind == "matching" and (
            not self.pairs or len(set(self.pairs.values())) != len(self.pairs)
        ):
            raise ValueError("Matching requires distinct pairs")
        if self.matching_order is not None and (
            self.kind != "matching"
            or sorted(self.matching_order.categories) != sorted(self.pairs)
            or sorted(self.matching_order.options) != sorted(self.pairs.values())
        ):
            raise ValueError(
                "Matching order must contain each category and option once"
            )
        return self


class AssessmentItem(Input):
    question_id: uuid.UUID
    points: Decimal = Field(gt=0, le=1000, max_digits=8, decimal_places=2)


class GenerationOptions(Input):
    request_id: uuid.UUID
    topic: str = Field(min_length=3, max_length=2000)
    count: int = Field(default=3, ge=1, le=5)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    language: Literal["es-CR", "en"] = "es-CR"


QuestionGenerationKind = Literal["single", "multiple", "matching", "short", "essay"]


class GenerationIn(GenerationOptions):
    kind: QuestionGenerationKind
    version_ids: list[uuid.UUID] = Field(min_length=1, max_length=10)


GENERATION_MAX_FILES = 3
GENERATION_FILE_BYTES = 5 * 1024 * 1024


class GenerationFileIn(Input):
    name: str = Field(min_length=1, max_length=200)
    pdf_base64: str = Field(
        min_length=1, max_length=4 * ((GENERATION_FILE_BYTES + 2) // 3)
    )


class QuestionDistributionItem(Input):
    count: int = Field(ge=1, le=5)
    points: Decimal = Field(gt=0, le=1000, max_digits=8, decimal_places=2)


class PlanningGenerationOptions(GenerationOptions):
    distribution: dict[QuestionGenerationKind | Literal["binary"], QuestionDistributionItem] | None = None
    planning_id: uuid.UUID
    kind: QuestionGenerationKind | None = None
    activity_kind: Literal["exam", "quiz", "assignment", "project"] | None = None
    output_format: Literal["questionnaire", "document"] = "questionnaire"

    @model_validator(mode="after")
    def valid_generation_target(self):
        if self.distribution is not None:
            if not self.distribution or self.kind or self.output_format != "questionnaire":
                raise ValueError("Invalid question distribution")
            if sum(item.count * item.points for item in self.distribution.values()) > 10000:
                raise ValueError("Total points cannot exceed 10000")
        if self.activity_kind is None and (
            self.kind is None or self.output_format != "questionnaire"
        ):
            raise ValueError("An activity type or a legacy question type is required")
        return self

    @property
    def uses_exam_guideline(self) -> bool:
        return self.activity_kind in (None, "exam")


class PlanningGenerationIn(PlanningGenerationOptions):
    files: list[GenerationFileIn] = Field(
        default_factory=list, max_length=GENERATION_MAX_FILES
    )


class GenerationFileReference(Input):
    name: str
    checksum: str


class PlanningGenerationRequest(PlanningGenerationOptions):
    guideline_id: uuid.UUID | None = None
    files: list[GenerationFileReference]


class GeneratedActivityDocument(Input):
    title: str = Field(min_length=2, max_length=200)
    body: str = Field(min_length=10, max_length=12000)


class GenerationOut(BaseModel):
    id: uuid.UUID
    activity_kind: Literal["exam", "quiz", "assignment", "project"] | None = None
    topic: str = ""
    status: str
    attempts: int
    error_code: str | None
    results: list[dict]


class ActivityIn(Input):
    title: str = Field(min_length=2, max_length=200)
    kind: Literal["material", "assignment", "project", "practice", "quiz", "exam"]
    description: str = Field(default="", max_length=10000)
    instructions: str = Field(default="", max_length=20000)
    opens_at: AwareDatetime
    closes_at: AwareDatetime
    points: Decimal = Field(ge=0, le=10000, max_digits=9, decimal_places=2)
    duration_minutes: int = Field(default=60, ge=1, le=480)
    max_attempts: int = Field(default=1, ge=1, le=10)
    show_solutions_on_submit: bool = False
    submission_mode: Literal["individual", "team"] = "individual"
    rubric: str = Field(default="", max_length=10000)
    resources: list[str] = Field(default_factory=list, max_length=20)
    questions: list[AssessmentItem] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def valid_assessment(self):
        if self.closes_at <= self.opens_at:
            raise ValueError("Availability dates are invalid")
        if len({q.question_id for q in self.questions}) != len(self.questions):
            raise ValueError("Duplicate question")
        if self.questions and sum(q.points for q in self.questions) != self.points:
            raise ValueError("Question scores must equal activity score")
        if self.kind in ("quiz", "exam") and self.submission_mode != "individual":
            raise ValueError("Assessments require individual attempts")
        return self


class UpdateActivity(Input):
    revision: int = Field(ge=1)
    content: ActivityIn


class ReuseActivity(Input):
    group_ids: list[uuid.UUID] = Field(min_length=1, max_length=20)


class TeacherActivityOut(BaseModel):
    subject_name: str
    subject_id: uuid.UUID
    level_id: uuid.UUID | None
    level_name: str | None
    starts_on: date
    instructions: str | None
    description: str | None
    id: uuid.UUID
    group_id: uuid.UUID
    title: str
    kind: str
    status: str


class ParticipantIn(Input):
    membership_id: uuid.UUID
    status: Literal["active", "revoked"] = "active"
    team_key: str | None = Field(default=None, min_length=1, max_length=80)


class AnswersIn(Input):
    revision: int = Field(ge=0)
    answers: dict[str, str | list[str] | dict[str, str]] = Field(max_length=100)


class PreviewAnswerIn(Input):
    answer: str | list[str] | dict[str, str] = Field(max_length=5000)


class PreviewMediaIn(Input):
    media_ids: list[uuid.UUID] = Field(min_length=1, max_length=10)


class PreviewMediaOut(BaseModel):
    urls: dict[str, str]


class PreviewAnswerOut(BaseModel):
    status: Literal["correct", "incorrect", "manual"]
    pair_results: dict[str, bool] | None = None
    feedback: str | None = None


class GradeIn(Input):
    revision: int = Field(ge=0)
    question_id: uuid.UUID
    points: Decimal = Field(ge=0, le=1000, max_digits=8, decimal_places=2)
    feedback: str = Field(min_length=1, max_length=5000)


class SubmissionIn(Input):
    mode: Literal["digital", "in_person"]
    text: str = Field(default="", max_length=30000)
    # Team composition is validated against active classroom participants.
    teammates: list[uuid.UUID] = Field(default_factory=list, max_length=20)
    attachments: list[uuid.UUID] = Field(default_factory=list, max_length=20)


class SubmissionGradeIn(Input):
    points: Decimal = Field(ge=0, le=10000, max_digits=9, decimal_places=2)
    feedback: str = Field(min_length=1, max_length=5000)
    release: bool = False


class EntityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class QuestionOut(EntityOut):
    family_id: uuid.UUID
    version: int
    content: dict


class StudentAttemptSummary(BaseModel):
    number: int
    status: str


class StudentActivityScore(BaseModel):
    earned_points: Decimal
    total_points: Decimal


class StudentResultSummary(StudentActivityScore):
    number: int


class ActivityOut(EntityOut):
    group_id: uuid.UUID
    status: str
    revision: int
    content: dict
    student_attempt: StudentAttemptSummary | None = None
    student_result: StudentResultSummary | None = None
    student_grade: StudentActivityScore | None = None


class ActivitySummaryOut(EntityOut):
    title: str
    kind: str
    status: str


class AttemptOut(EntityOut):
    status: str
    number: int
    revision: int
    server_time: datetime
    expires_at: datetime
    answers: dict
    questions: list[dict]
    grades: dict | None
    solutions: dict[str, list[str]] | None = None
