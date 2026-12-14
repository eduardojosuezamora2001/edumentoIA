import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CapabilitiesOut(BaseModel):
    manage: bool
    my_groups: bool
    close_year: bool


class CampusIn(Input):
    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=2, max_length=200)
    status: Literal["active", "unavailable", "archived"] = "active"


class ProgramIn(Input):
    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=2000)
    kind: Literal["formal", "independent"]
    modality: str = Field(min_length=2, max_length=80)
    organization_mode: Literal["section_based", "course_based", "hybrid"] | None = None
    allow_direct_enrollment: bool = False
    duration_unit: Literal["period", "week", "hour"]
    duration_value: int = Field(gt=0)
    status: Literal["draft", "active", "archived"] = "draft"

    @model_validator(mode="after")
    def validate_direct_enrollment(self):
        if self.allow_direct_enrollment and self.organization_mode not in (
            "course_based",
            "hybrid",
        ):
            raise ValueError("Direct enrollment requires course or hybrid organization")
        return self


class CycleIn(Input):
    program_id: uuid.UUID
    name: str = Field(min_length=2, max_length=160)
    position: int = Field(gt=0)


class LevelIn(Input):
    program_id: uuid.UUID
    cycle_id: uuid.UUID | None = None
    name: str = Field(min_length=2, max_length=160)
    position: int = Field(gt=0)


class SubjectIn(Input):
    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=2, max_length=200)
    status: Literal["active", "archived"] = "active"


class ProgramSubjectIn(Input):
    program_id: uuid.UUID
    level_id: uuid.UUID | None = None
    subject_id: uuid.UUID


class PeriodIn(Input):
    program_id: uuid.UUID
    name: str = Field(min_length=2, max_length=160)
    starts_on: date
    ends_on: date
    status: Literal["planned", "active", "closed"] = "planned"

    @model_validator(mode="after")
    def dates_in_order(self):
        if self.ends_on <= self.starts_on:
            raise ValueError("ends_on must be after starts_on")
        return self


class OfferingIn(Input):
    program_subject_id: uuid.UUID
    period_id: uuid.UUID
    status: Literal["planned", "active", "closed"] = "planned"


class GroupIn(Input):
    offering_id: uuid.UUID
    campus_id: uuid.UUID
    code: str = Field(min_length=1, max_length=40)
    capacity: int = Field(gt=0)
    status: Literal["planned", "active", "closed"] = "planned"


class AssignmentIn(Input):
    group_id: uuid.UUID
    membership_id: uuid.UUID


class SectionIn(Input):
    program_id: uuid.UUID
    period_id: uuid.UUID
    level_id: uuid.UUID
    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=2, max_length=160)
    status: Literal["active", "archived"] = "active"


class SectionGroupIn(Input):
    section_id: uuid.UUID
    group_id: uuid.UUID
    required: bool = True


class ResourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    institution_id: uuid.UUID


class CampusOut(ResourceOut):
    code: str
    name: str
    status: str


class ProgramOut(ResourceOut):
    code: str
    name: str
    description: str
    kind: str
    modality: str
    organization_mode: str | None = None
    allow_direct_enrollment: bool = False
    duration_unit: str
    duration_value: int
    status: str


class CycleOut(ResourceOut):
    program_id: uuid.UUID
    name: str
    position: int


class LevelOut(CycleOut):
    cycle_id: uuid.UUID | None = None


class SubjectOut(ResourceOut):
    code: str
    name: str
    status: str


class ProgramSubjectOut(ResourceOut):
    program_id: uuid.UUID
    level_id: uuid.UUID | None
    subject_id: uuid.UUID


class PeriodOut(ResourceOut):
    program_id: uuid.UUID
    name: str
    starts_on: date
    ends_on: date
    status: str


class OfferingOut(ResourceOut):
    program_subject_id: uuid.UUID
    program_id: uuid.UUID
    period_id: uuid.UUID
    status: str


class GroupOut(ResourceOut):
    offering_id: uuid.UUID
    campus_id: uuid.UUID
    code: str
    capacity: int
    status: str


class AssignmentOut(ResourceOut):
    group_id: uuid.UUID
    membership_id: uuid.UUID
    status: str


class SectionOut(ResourceOut):
    program_id: uuid.UUID
    period_id: uuid.UUID
    level_id: uuid.UUID
    code: str
    name: str
    status: str


class SectionGroupOut(ResourceOut):
    section_id: uuid.UUID
    group_id: uuid.UUID
    required: bool


class CatalogReferenceIn(Input):
    level_position: int = Field(ge=0, le=2147483647)
    version_id: uuid.UUID


class CatalogItemDetails(Input):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=2, max_length=200)
    kind: Literal["subject", "course", "specialty"]
    cycle_code: str | None = Field(default=None, min_length=1, max_length=40)
    grade_position: int | None = Field(default=None, ge=1, le=2147483647)


class CatalogItemIn(CatalogItemDetails):
    reference: CatalogReferenceIn | None = None


class CatalogItemWithRegulationIn(CatalogItemDetails):
    evidence_ref: str = Field(min_length=3, max_length=1000)
    level_position: int = Field(ge=0, le=2147483647)
    analyze_pdf: bool = True


class CatalogItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name: str
    kind: str
    cycle_code: str | None
    grade_position: int | None


class CatalogCycleOption(BaseModel):
    code: str
    grades: tuple[int, ...]


class CatalogReferenceOut(BaseModel):
    version_id: uuid.UUID
    title: str
    number: int


class CatalogDefaultOut(CatalogReferenceOut):
    level_position: int


class CatalogRegulationIn(Input):
    title: str = Field(min_length=1, max_length=200)
    evidence_ref: str = Field(min_length=3, max_length=1000)


class CatalogRegulationQuery(CatalogRegulationIn):
    replaces: uuid.UUID | None = None
    keep_pdf: bool = False


class CatalogRegulationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    title: str
    level_position: int
    number: int
    evidence_ref: str
    published_at: datetime
    index_status: Literal[
        "deferred", "queued", "running", "ready", "needs_review", "failed"
    ]


class PlanningAnalysisOut(BaseModel):
    regulation: CatalogRegulationOut | None
    summaries: dict[int, list[str]]
    summary_status: Literal["pending", "ready", "failed"] | None = None


class ClassroomReferenceOut(BaseModel):
    provisioned: bool
    reference: CatalogReferenceOut | None
    regulation: CatalogRegulationOut | None = None
    catalog_item: CatalogItemOut | None = None


class CatalogSourceOut(BaseModel):
    url: str
    expires_in: int


class CatalogAdoptionIn(Input):
    item_id: uuid.UUID
    program_id: uuid.UUID
    level_id: uuid.UUID | None = None
    existing_subject_id: uuid.UUID | None = None


class CatalogClassroomIn(Input):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    program_subject_id: uuid.UUID
    section_id: uuid.UUID | None = None
    period_id: uuid.UUID | None = None
    code: str | None = Field(default=None, min_length=1, max_length=40)
    campus_id: uuid.UUID
    membership_id: uuid.UUID
    capacity: int = Field(gt=0)

    @model_validator(mode="after")
    def select_section_or_course(self):
        if self.section_id is None:
            if self.period_id is None or self.code is None:
                raise ValueError("A course requires a period and group code")
        elif self.period_id is not None or self.code is not None:
            raise ValueError("The section determines the period and group code")
        return self


class SectionAssignmentsIn(Input):
    section_id: uuid.UUID
    campus_id: uuid.UUID
    membership_id: uuid.UUID
    program_subject_ids: set[uuid.UUID] = Field(min_length=1, max_length=30)
    capacity: int = Field(gt=0)
    replace: bool = False


class CatalogClassroomOut(BaseModel):
    group_id: uuid.UUID
    assignment_id: uuid.UUID
    version_id: uuid.UUID | None
    has_regulation: bool = False


class CatalogTeachingOption(BaseModel):
    id: uuid.UUID
    program_id: uuid.UUID
    level_id: uuid.UUID | None
    label: str


class InstitutionCatalogOptions(BaseModel):
    items: list[CatalogItemOut]
    cycles: list[CatalogCycleOption]
    programs: list[ProgramOut]
    levels: list[LevelOut]
    subjects: list[SubjectOut]
    adopted: list[CatalogTeachingOption]


class CatalogTeacherOption(BaseModel):
    id: uuid.UUID
    label: str
