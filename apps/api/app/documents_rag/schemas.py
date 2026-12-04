import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class DocumentIn(Input):
    title: str = Field(min_length=2, max_length=200)
    scope: Literal["personal", "institutional", "official"] = "institutional"
    provenance: str = Field(min_length=3, max_length=2000)
    license: str = Field(min_length=3, max_length=1000)
    program_id: uuid.UUID | None = None
    level_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def level_needs_program(self):
        if self.level_id and not self.program_id:
            raise ValueError("A level requires its program")
        return self


class CitationIn(Input):
    chunk_id: uuid.UUID
    quote: str = Field(min_length=5, max_length=1500)


class Answer(Input):
    supported: bool
    answer: str = Field(max_length=16000)
    citations: list[CitationIn] = Field(default_factory=list, max_length=12)


class CurriculumItem(CitationIn):
    kind: Literal[
        "objective", "competency", "content", "indicator", "unit", "outcome", "other"
    ]
    label: str = Field(min_length=2, max_length=1000)


class Proposal(Input):
    items: list[CurriculumItem] = Field(max_length=100)


class ReviewIn(Input):
    revision: int = Field(ge=0)
    decision: Literal["edit", "approve", "reject"]
    proposal: Proposal


class QueryIn(Input):
    prompt: str = Field(min_length=3, max_length=2000)
    version_ids: list[uuid.UUID] = Field(default_factory=list, max_length=10)
    conversation_id: uuid.UUID | None = None
    group_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def require_general_sources(self):
        if not self.version_ids and self.group_id is None:
            raise ValueError("General queries require published sources")
        return self


class PlanIn(QueryIn):
    group_id: uuid.UUID = Field(...)
    duration_minutes: int = Field(ge=1, le=480)
    objectives: str = Field(min_length=2, max_length=3000)
    strategies: str = Field(default="", max_length=3000)


class CurriculumIn(Input):
    code: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=2, max_length=200)
    kind: Literal["curriculum", "institutional_plan"] = "curriculum"


class ScopeIn(CitationIn):
    version_id: uuid.UUID
    program_id: uuid.UUID
    subject_id: uuid.UUID | None = None
    level_id: uuid.UUID | None = None
    cycle_id: uuid.UUID | None = None
    layer: Literal["program", "level", "cycle"]
    basis: Literal["explicit", "adaptation"]

    @model_validator(mode="after")
    def validate_layer(self):
        if (self.level_id is not None, self.cycle_id is not None) != {
            "program": (False, False),
            "level": (True, False),
            "cycle": (False, True),
        }[self.layer]:
            raise ValueError("Scope layer must match its program, level or cycle")
        return self


class EditionIn(Input):
    scopes: list[ScopeIn] = Field(min_length=1, max_length=500)


class CurriculumAssignmentIn(Input):
    edition_id: uuid.UUID
    program_id: uuid.UUID
    subject_id: uuid.UUID | None = None
    level_id: uuid.UUID | None = None
    offering_id: uuid.UUID | None = None
    group_id: uuid.UUID | None = None
    starts_on: date
    ends_on: date | None = None

    @model_validator(mode="after")
    def validate_dates(self):
        if self.ends_on is not None and self.ends_on <= self.starts_on:
            raise ValueError("End date must be after the start date")
        return self


class CurriculumOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    title: str
    kind: Literal["curriculum", "institutional_plan"]


class EditionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    curriculum_id: uuid.UUID
    number: int
    published_at: datetime | None
    published_by: uuid.UUID | None


class AssignmentOut(CurriculumAssignmentIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    assigned_by: uuid.UUID


class GroupReferenceOut(BaseModel):
    edition_id: uuid.UUID
    edition_number: int
    kind: Literal["curriculum", "institutional_plan"]
    title: str
    published_at: datetime
    version_id: uuid.UUID
    version_number: int
    document_id: uuid.UUID
    document_title: str
    scope: Literal["institutional", "official"]
    provenance: str
    license: str


class PlanEdit(Input):
    revision: int = Field(ge=1)
    text: str = Field(min_length=2, max_length=30000)
    approve: bool = False


class PlanApplicationIn(Input):
    group_id: uuid.UUID
    plan_revision: int = Field(ge=1)


class PlanProgressIn(Input):
    revision: int = Field(ge=0)
    progress: int = Field(ge=0, le=100)
    notes: str = Field(default="", max_length=2000)


class PlanApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    plan_id: uuid.UUID
    plan_revision: int
    group_id: uuid.UUID
    progress: int
    notes: str
    revision: int
    updated_at: datetime


class DocumentOut(BaseModel):
    id: uuid.UUID
    title: str
    scope: str
    provenance: str
    license: str
    program_id: uuid.UUID | None
    level_id: uuid.UUID | None
    subject_id: uuid.UUID | None


class VersionOut(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    number: int
    revision: int
    status: str
    pages: int
    proposal: dict
    created_at: datetime


class VersionDetailOut(VersionOut):
    review_allowed: bool
    scope_review_allowed: bool = False
    job: dict | None


class SourceCitationOut(CitationIn):
    version_id: uuid.UUID
    page: int
    section: str
    document_title: str
    version_number: int | None


class RagAnswerOut(BaseModel):
    supported: bool
    answer: str
    citations: list[SourceCitationOut]
    kind: str
    model: str
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    edition_ids: list[uuid.UUID] = Field(default_factory=list)
