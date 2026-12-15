import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class StudentIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    display_name: str = Field(min_length=2, max_length=200)
    linked_user_id: uuid.UUID | None = None


class StudentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    display_name: str
    status: str
    linked_user_id: uuid.UUID | None


class StudentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    display_name: str | None = Field(default=None, min_length=2, max_length=200)
    linked_user_id: uuid.UUID | None = None
    status: Literal["active", "inactive"] | None = None
    reason: str = Field(min_length=3, max_length=500)


class StudentRevisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    old_payload: dict
    new_payload: dict
    reason: str
    changed_by: uuid.UUID
    changed_at: datetime


class EnrollmentIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    group_id: uuid.UUID
    special_reason: str | None = Field(default=None, min_length=3, max_length=500)


class EnrollmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    record_id: uuid.UUID
    group_id: uuid.UUID
    status: Literal["active", "withdrawn", "transferred"]
    started_at: datetime
    ended_at: datetime | None
    manual_origin: Literal["direct", "special"] | None = None


class SectionPlacementIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    section_id: uuid.UUID
    reason: str = Field(min_length=3, max_length=500)
    optional_groups: set[uuid.UUID] = Field(default_factory=set, max_length=100)
    excluded_groups: set[uuid.UUID] = Field(default_factory=set, max_length=100)


class SectionTransferIn(SectionPlacementIn):
    previous_id: uuid.UUID


class GroupTransferIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    group_id: uuid.UUID
    reason: str = Field(min_length=3, max_length=500)


class GroupTransferOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    source_id: uuid.UUID
    destination_id: uuid.UUID
    decided_by: uuid.UUID
    effective_at: datetime
    reason: str


class SectionMembershipOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    section_id: uuid.UUID
    period_id: uuid.UUID
    previous_id: uuid.UUID | None
    started_at: datetime
    ended_at: datetime | None
    assigned_by: uuid.UUID
    reason: str


class SectionTransferPreview(BaseModel):
    kept: list[uuid.UUID]
    closed: list[uuid.UUID]
    added: list[uuid.UUID]
    conflicts: list[
        Literal[
            "active_attempt",
            "published_grade",
            "unavailable_group",
            "group_capacity",
            "closed_group",
        ]
    ]


class GuardianLinkIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    guardian_user_id: uuid.UUID
    relationship_type: str = Field(min_length=2, max_length=80)
    evidence_ref: str = Field(min_length=3, max_length=1000)
    can_view_attendance: bool = False
    can_view_grades: bool = False


class GuardianLinkUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    relationship_type: str = Field(min_length=2, max_length=80)
    evidence_ref: str = Field(min_length=3, max_length=1000)
    can_view_attendance: bool
    can_view_grades: bool


class GuardianLinkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    record_id: uuid.UUID
    guardian_user_id: uuid.UUID
    relationship_type: str
    can_view_attendance: bool
    can_view_grades: bool
    status: Literal["active", "revoked"]
    verified_at: datetime
    revoked_at: datetime | None


class LinkedStudentOut(BaseModel):
    record_id: uuid.UUID
    display_name: str
    relationship_type: str
    can_view_attendance: bool
    can_view_grades: bool


class LinkedAttendanceOut(BaseModel):
    occurs_on: date
    status: Literal["present", "absent", "late"]
    justified: bool


class PublishedGradeOut(BaseModel):
    feedback: str | None = None
    group_id: uuid.UUID
    activity_id: uuid.UUID
    activity_title: str
    kind: str = ""
    points: Decimal
    max_points: Decimal
    recorded_at: datetime


Category = Literal["very_minor", "minor", "serious", "very_serious", "critical"]


class ConductReportIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    category: Category
    occurred_at: AwareDatetime
    description: str = Field(min_length=10, max_length=4000)
    proposed_action: str | None = Field(default=None, min_length=3, max_length=1500)


class ConductReportOut(ConductReportIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    created_at: datetime
    reference_points: int
    issuer_name: str | None = None
    subject_name: str | None = None


class StudentConductOut(BaseModel):
    year: int
    score: int
    reports: list[ConductReportOut]


class TransferRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    record_id: uuid.UUID
    destination_id: uuid.UUID
    guardian_link_id: uuid.UUID
    evidence_verified: Literal[True]
    evidence_ref: str = Field(min_length=5, max_length=1000)
    guardian_phone: str | None = Field(default=None, pattern=r"^\+?[0-9 ()-]{7,30}$")


class TransferDecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    section_id: uuid.UUID | None = None
    note: str = Field(min_length=3, max_length=1500)


class TransferConfirmationIn(BaseModel):
    decided_at: AwareDatetime


class CenterLocationIn(BaseModel):
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)


class TransferCenterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    institution_type: str
    official_code: str | None
    jurisdiction: str | None
    map_coordinates: str | None


class TransferSectionOut(BaseModel):
    id: uuid.UUID
    name: str
    level: str
    period: str


class TransferGuardianOut(BaseModel):
    id: uuid.UUID
    name: str | None
    relationship_type: str


class InstitutionTransferOut(BaseModel):
    id: uuid.UUID
    student_name: str
    source: TransferCenterOut
    destination: TransferCenterOut
    section: TransferSectionOut | None
    status: str
    created_at: datetime
    expires_at: datetime
    expired: bool
    decided_at: datetime | None
    decision_note: str | None
    completed_at: datetime | None


class AcademicEnrollmentOut(BaseModel):
    enrollment_id: uuid.UUID | None = None
    group_id: uuid.UUID
    group: str
    period: str
    year: int
    status: str
    started_at: datetime
    ended_at: datetime | None
    subject_name: str | None = None
    teacher_names: list[str] = Field(default_factory=list)


class LinkedActivityOut(BaseModel):
    id: uuid.UUID
    group_id: uuid.UUID
    title: str
    kind: str
    due_at: str | None


class AssessmentGradeOut(BaseModel):
    activity_id: uuid.UUID
    activity_title: str
    kind: str
    group_id: uuid.UUID
    attempt_number: int
    points: Decimal
    max_points: Decimal


class GuardianAnswerOut(BaseModel):
    feedback: str | None = None
    id: uuid.UUID
    prompt: str
    kind: str
    options: list[dict[str, str]]
    left: list[str] | None = None
    right: list[str] | None = None
    answer: str | list[str] | dict[str, str] | None
    earned_points: Decimal
    max_points: Decimal


class GuardianActivityReviewOut(BaseModel):
    answers: list[GuardianAnswerOut] = Field(default_factory=list)
    submission_text: str | None = None


class AcademicSectionHistoryOut(BaseModel):
    id: uuid.UUID
    section_id: uuid.UUID
    code: str
    period: str
    year: int
    started_at: datetime
    ended_at: datetime | None


class AcademicRecordOut(BaseModel):
    current_sections: list[str] = Field(default_factory=list)
    section_history: list[AcademicSectionHistoryOut] = Field(default_factory=list)
    record_id: uuid.UUID
    institution_id: uuid.UUID
    institution_name: str
    student_name: str
    enrollments: list[AcademicEnrollmentOut]
    attendance: list[LinkedAttendanceOut]
    grades: list[PublishedGradeOut]
    assessment_grades: list[AssessmentGradeOut] = Field(default_factory=list)
    conduct: list[ConductReportOut]
    activities: list[LinkedActivityOut]


class AcademicSummaryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    language: Literal["es-CR", "en"]


class AcademicYearFeedback(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    year: int
    feedback: str = Field(min_length=1, max_length=420)


class AcademicCareerEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    year: int
    subject: str = Field(min_length=1, max_length=200)


class AcademicCareerIdea(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    area: str = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=1, max_length=350)
    evidence: list[AcademicCareerEvidence] = Field(min_length=1, max_length=4)


class AcademicSummaryResult(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    overview: str = Field(min_length=1, max_length=1400)
    evidence_years: list[int] = Field(min_length=1, max_length=15)
    year_feedback: list[AcademicYearFeedback] = Field(min_length=1, max_length=15)
    career_ideas: list[AcademicCareerIdea] = Field(max_length=3)
    suggestions: list[Annotated[str, Field(min_length=1, max_length=300)]] = Field(
        max_length=4
    )


class AcademicSummaryOut(BaseModel):
    status: Literal["idle", "insufficient", "queued", "running", "ready", "failed"]
    result: AcademicSummaryResult | None = None


class TransferReviewOut(BaseModel):
    record: AcademicRecordOut
    guardian_name: str | None
    guardian_phone: str | None
    relationship_type: str
