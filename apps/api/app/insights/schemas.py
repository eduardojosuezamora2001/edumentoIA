import uuid
from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


BrowserEventKind = Literal[
    "heartbeat",
    "online",
    "offline",
    "visible",
    "hidden",
    "focus",
    "blur",
    "fullscreen_enter",
    "fullscreen_exit",
    "technical_error",
    "autosave_failed",
]


class BrowserEventIn(Input):
    client_event_id: uuid.UUID
    kind: BrowserEventKind
    error_code: Literal["network", "timeout", "conflict", "unknown"] | None = None
    reported_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def error_requires_code(self):
        if (
            self.kind in ("technical_error", "autosave_failed")
            and self.error_code is None
        ):
            raise ValueError("Technical events require a bounded error code")
        if self.kind not in ("technical_error", "autosave_failed") and self.error_code:
            raise ValueError("Only technical events accept an error code")
        return self


class EventOut(BaseModel):
    id: uuid.UUID
    attempt_id: uuid.UUID
    kind: str
    source: Literal["browser", "server"]
    observed_at: datetime
    metadata: dict = Field(default_factory=dict)


class ReviewIn(Input):
    event_id: uuid.UUID | None = None
    classification: Literal["technical", "explained", "inconclusive", "follow_up"]
    observation: str = Field(min_length=5, max_length=2000)


class ReviewOut(BaseModel):
    id: uuid.UUID
    attempt_id: uuid.UUID
    event_id: uuid.UUID | None
    reviewer_id: uuid.UUID
    classification: str
    observation: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MonitoredAttempt(BaseModel):
    id: uuid.UUID
    student_id: uuid.UUID
    display_name: str | None
    status: str
    started_at: datetime
    expires_at: datetime
    remaining_seconds: int
    answered: int
    total_questions: int
    connectivity: Literal["online", "offline", "unknown"]
    last_activity_at: datetime | None
    latest_signal: str | None


class MonitoringSnapshot(BaseModel):
    activity_id: uuid.UUID
    title: str
    server_time: datetime
    attempts: list[MonitoredAttempt]


class CoverageLinkIn(Input):
    version_id: uuid.UUID
    objective_index: int = Field(ge=0, le=999)
    activity_id: uuid.UUID | None = None
    plan_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def one_resource(self):
        if (self.activity_id is None) == (self.plan_id is None):
            raise ValueError("Link exactly one plan or activity")
        return self


class CoverageLinkOut(BaseModel):
    id: uuid.UUID
    objective_index: int
    activity_id: uuid.UUID | None
    plan_id: uuid.UUID | None

    model_config = ConfigDict(from_attributes=True)


class CoverageItem(BaseModel):
    index: int
    label: str
    kind: str
    planned_count: int
    activity_count: int
    worked: bool


class CoverageOut(BaseModel):
    version_id: uuid.UUID
    group_id: uuid.UUID
    subject_id: uuid.UUID | None
    items: list[CoverageItem]
    linked_activity_count: int
    unlinked_count: int
    note: str = "A documented activity does not demonstrate learning mastery."


class AnalyticsOut(BaseModel):
    group_id: uuid.UUID
    subject_id: uuid.UUID
    period_id: uuid.UUID
    enrolled: int
    assessments: int
    students_with_attempts: int
    completed_attempts: int
    released_results: int
    average_released_percent: float | None
    result_distribution: dict[str, int]
    activities_published: int
    submissions: int
    delivery_rate_percent: float | None
    attendance: dict[str, int]
    monthly_released_average: list[dict]


class RecommendationIn(Input):
    request_id: uuid.UUID
    version_id: uuid.UUID
    language: Literal["es-CR", "en"] = "es-CR"


class Suggestion(Input):
    objective_index: int = Field(ge=0)
    kind: Literal["reinforcement", "review", "strategy", "resource", "plan_adjustment"]
    title: str = Field(min_length=3, max_length=160)
    rationale: str = Field(min_length=10, max_length=1000)
    proposed_action: str = Field(min_length=10, max_length=2000)


class RecommendationResult(Input):
    suggestions: list[Suggestion] = Field(max_length=5)


class RecommendationOut(BaseModel):
    id: uuid.UUID
    group_id: uuid.UUID
    version_id: uuid.UUID
    status: str
    review_status: str
    error_code: str | None
    result: dict
    created_at: datetime
    reviewed_at: datetime | None
    review_note: str | None

    model_config = ConfigDict(from_attributes=True)


class RecommendationReviewIn(Input):
    decision: Literal["accepted", "dismissed"]
    note: str = Field(min_length=5, max_length=1000)
