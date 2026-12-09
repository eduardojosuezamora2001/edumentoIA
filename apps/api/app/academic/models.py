import uuid
from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.database import Base
from app.identity_access.models import now_utc


class WeeklyScheduleTemplate(Base):
    __tablename__ = "academic_schedule_templates"

    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id"), primary_key=True
    )
    rows: Mapped[list[dict]] = mapped_column(JSON)


class Campus(Base):
    __tablename__ = "institution_campuses"
    __table_args__ = (
        UniqueConstraint("institution_id", "code"),
        UniqueConstraint("id", "institution_id"),
        CheckConstraint("status IN ('active','unavailable','archived')"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    code: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), default="active")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class Program(Base):
    __tablename__ = "education_programs"
    __table_args__ = (
        UniqueConstraint("institution_id", "code"),
        UniqueConstraint("id", "institution_id"),
        CheckConstraint("kind IN ('formal','independent')"),
        CheckConstraint(
            "organization_mode IN ('section_based','course_based','hybrid')",
            name="ck_program_organization_mode",
        ),
        CheckConstraint(
            "NOT allow_direct_enrollment OR coalesce(organization_mode IN ('course_based','hybrid'), false)",
            name="ck_program_direct_enrollment",
        ),
        CheckConstraint("duration_unit IN ('period','week','hour')"),
        CheckConstraint("duration_value > 0"),
        CheckConstraint("status IN ('draft','active','archived')"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    code: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(String(2000), default="")
    kind: Mapped[str] = mapped_column(String(20))
    modality: Mapped[str] = mapped_column(String(80))
    organization_mode: Mapped[str | None] = mapped_column(String(20))
    allow_direct_enrollment: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )
    duration_unit: Mapped[str] = mapped_column(String(20))
    duration_value: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class Cycle(Base):
    __tablename__ = "education_cycles"
    __table_args__ = (
        ForeignKeyConstraint(
            ["program_id", "institution_id"],
            ["education_programs.id", "education_programs.institution_id"],
            name="fk_cycle_program",
        ),
        UniqueConstraint("id", "program_id", "institution_id"),
        UniqueConstraint("program_id", "position"),
        CheckConstraint("position > 0", name="ck_cycle_position"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    program_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    name: Mapped[str] = mapped_column(String(160))
    position: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class Level(Base):
    __tablename__ = "program_levels"
    __table_args__ = (
        ForeignKeyConstraint(
            ["program_id", "institution_id"],
            ["education_programs.id", "education_programs.institution_id"],
        ),
        UniqueConstraint("program_id", "position"),
        UniqueConstraint("id", "institution_id"),
        UniqueConstraint("id", "program_id", "institution_id"),
        ForeignKeyConstraint(
            ["cycle_id", "program_id", "institution_id"],
            [
                "education_cycles.id",
                "education_cycles.program_id",
                "education_cycles.institution_id",
            ],
            name="fk_level_cycle",
        ),
        Index("ix_level_cycle", "cycle_id"),
        CheckConstraint("position > 0"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    program_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    cycle_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    name: Mapped[str] = mapped_column(String(160))
    position: Mapped[int] = mapped_column(Integer)


class Subject(Base):
    __tablename__ = "subjects"
    __table_args__ = (
        UniqueConstraint("institution_id", "code"),
        UniqueConstraint("id", "institution_id"),
        UniqueConstraint(
            "institution_id", "organization_item_id", name="uq_subject_catalog_item"
        ),
        Index("ix_subject_catalog_item", "organization_item_id"),
        CheckConstraint("status IN ('active','archived')"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    organization_item_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("organization_academic_items.id")
    )
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    code: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), default="active")


class ProgramSubject(Base):
    __tablename__ = "program_subjects"
    __table_args__ = (
        ForeignKeyConstraint(
            ["program_id", "institution_id"],
            ["education_programs.id", "education_programs.institution_id"],
            name="fk_program_subject_program",
        ),
        ForeignKeyConstraint(
            ["level_id", "program_id", "institution_id"],
            [
                "program_levels.id",
                "program_levels.program_id",
                "program_levels.institution_id",
            ],
        ),
        ForeignKeyConstraint(
            ["subject_id", "institution_id"], ["subjects.id", "subjects.institution_id"]
        ),
        UniqueConstraint("id", "institution_id"),
        UniqueConstraint("id", "program_id", "institution_id"),
        UniqueConstraint("institution_id", "program_id", "level_id", "subject_id"),
        Index(
            "uq_program_subject_without_level",
            "institution_id",
            "program_id",
            "subject_id",
            unique=True,
            postgresql_where=text("level_id IS NULL"),
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    program_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    level_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    subject_id: Mapped[uuid.UUID] = mapped_column(Uuid)


class Period(Base):
    __tablename__ = "academic_periods"
    __table_args__ = (
        ForeignKeyConstraint(
            ["program_id", "institution_id"],
            ["education_programs.id", "education_programs.institution_id"],
        ),
        UniqueConstraint("id", "institution_id"),
        UniqueConstraint("id", "program_id", "institution_id"),
        CheckConstraint("ends_on > starts_on"),
        CheckConstraint("status IN ('planned','active','closed')"),
        Index("ix_period_institution_dates", "institution_id", "starts_on", "ends_on"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    program_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    name: Mapped[str] = mapped_column(String(160))
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="planned")


class Section(Base):
    __tablename__ = "academic_sections"
    __table_args__ = (
        ForeignKeyConstraint(
            ["period_id", "program_id", "institution_id"],
            [
                "academic_periods.id",
                "academic_periods.program_id",
                "academic_periods.institution_id",
            ],
            name="fk_section_period",
        ),
        ForeignKeyConstraint(
            ["level_id", "program_id", "institution_id"],
            [
                "program_levels.id",
                "program_levels.program_id",
                "program_levels.institution_id",
            ],
            name="fk_section_level",
        ),
        UniqueConstraint("id", "institution_id"),
        UniqueConstraint("institution_id", "period_id", "level_id", "code"),
        UniqueConstraint(
            "id", "period_id", "institution_id", name="uq_section_period_scope"
        ),
        CheckConstraint("status IN ('active','archived')", name="ck_section_status"),
        Index("ix_section_level", "level_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    program_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    period_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    level_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    code: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(160))
    status: Mapped[str] = mapped_column(String(20), default="active")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class Offering(Base):
    __tablename__ = "course_offerings"
    __table_args__ = (
        ForeignKeyConstraint(
            ["program_subject_id", "program_id", "institution_id"],
            [
                "program_subjects.id",
                "program_subjects.program_id",
                "program_subjects.institution_id",
            ],
        ),
        ForeignKeyConstraint(
            ["period_id", "program_id", "institution_id"],
            [
                "academic_periods.id",
                "academic_periods.program_id",
                "academic_periods.institution_id",
            ],
        ),
        UniqueConstraint("id", "institution_id"),
        UniqueConstraint("institution_id", "program_subject_id", "period_id"),
        CheckConstraint("status IN ('planned','active','closed')"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    program_subject_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    program_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    period_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    status: Mapped[str] = mapped_column(String(20), default="planned")


class Group(Base):
    __tablename__ = "class_groups"
    __table_args__ = (
        ForeignKeyConstraint(
            ["offering_id", "institution_id"],
            ["course_offerings.id", "course_offerings.institution_id"],
        ),
        ForeignKeyConstraint(
            ["campus_id", "institution_id"],
            ["institution_campuses.id", "institution_campuses.institution_id"],
        ),
        UniqueConstraint("id", "institution_id"),
        UniqueConstraint("offering_id", "code"),
        CheckConstraint("capacity > 0"),
        CheckConstraint("status IN ('planned','active','closed')"),
        Index("ix_group_institution", "institution_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    offering_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    campus_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    code: Mapped[str] = mapped_column(String(40))
    capacity: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="planned")


class SectionGroup(Base):
    __tablename__ = "class_group_sections"
    __table_args__ = (
        ForeignKeyConstraint(
            ["section_id", "institution_id"],
            ["academic_sections.id", "academic_sections.institution_id"],
            name="fk_section_group_section",
        ),
        ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
            name="fk_section_group_group",
        ),
        UniqueConstraint("section_id", "group_id"),
        Index("ix_section_group_group", "group_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    section_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    required: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class TeachingAssignment(Base):
    __tablename__ = "teaching_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
        ForeignKeyConstraint(
            ["membership_id", "institution_id"],
            ["institution_memberships.id", "institution_memberships.institution_id"],
        ),
        UniqueConstraint("group_id", "membership_id"),
        CheckConstraint("status IN ('active','ended')"),
        Index("ix_teacher_membership", "membership_id", "status"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    membership_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    status: Mapped[str] = mapped_column(String(20), default="active")
    assigned_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class WeeklyClassBlock(Base):
    __tablename__ = "weekly_class_blocks"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="ck_weekly_class_day"),
        CheckConstraint(
            "start_minute >= 0 AND end_minute <= 1440 AND start_minute < end_minute",
            name="ck_weekly_class_minutes",
        ),
        Index("ix_weekly_class_assignment", "assignment_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    assignment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("teaching_assignments.id"), nullable=False
    )
    weekday: Mapped[int] = mapped_column(Integer)
    start_minute: Mapped[int] = mapped_column(Integer)
    end_minute: Mapped[int] = mapped_column(Integer)


class OrganizationAcademicItem(Base):
    __tablename__ = "organization_academic_items"
    __table_args__ = (
        UniqueConstraint("organization_id", "code"),
        CheckConstraint("kind IN ('subject','course','specialty')"),
        CheckConstraint(
            "grade_position IS NULL OR (cycle_code IS NOT NULL AND grade_position > 0)",
            name="ck_catalog_grade_requires_cycle",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("governing_organizations.id")
    )
    code: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(20))
    cycle_code: Mapped[str | None] = mapped_column(String(40))
    grade_position: Mapped[int | None] = mapped_column(Integer)


class OrganizationAcademicReference(Base):
    __tablename__ = "organization_academic_references"
    __table_args__ = (CheckConstraint("level_position >= 0"),)
    item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organization_academic_items.id"), primary_key=True
    )
    level_position: Mapped[int] = mapped_column(Integer, primary_key=True)
    version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("curriculum_document_versions.id"), index=True
    )


class CatalogRegulation(Base):
    __tablename__ = "catalog_regulations"
    __table_args__ = (
        UniqueConstraint("item_id", "level_position", "number"),
        CheckConstraint("level_position >= 0 AND number > 0 AND size > 0"),
        CheckConstraint(
            "index_status IN ('deferred','queued','running','ready','needs_review','failed')",
            name="ck_catalog_regulation_index_status",
        ),
        Index(
            "ix_catalog_regulations_pending_index",
            "index_available_at",
            postgresql_where=text(
                "retired_at IS NULL AND index_status IN ('queued','running')"
            ),
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organization_academic_items.id")
    )
    level_position: Mapped[int] = mapped_column(Integer)
    number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200))
    evidence_ref: Mapped[str] = mapped_column(String(1000))
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checksum: Mapped[str] = mapped_column(String(64))
    size: Mapped[int] = mapped_column(Integer)
    published_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
    index_status: Mapped[str] = mapped_column(String(16), server_default="queued")
    index_attempts: Mapped[int] = mapped_column(Integer, server_default="0")
    index_token: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    index_available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )
    grade_summaries: Mapped[dict[str, list[str]] | None] = mapped_column(
        JSON(none_as_null=True)
    )


class CatalogPlanningFragment(Base):
    __tablename__ = "catalog_planning_fragments"
    __table_args__ = (
        Index("ix_catalog_planning_fragments_regulation_id", "regulation_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    regulation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("catalog_regulations.id", ondelete="CASCADE")
    )
    page: Mapped[int] = mapped_column(Integer)
    section: Mapped[str] = mapped_column(String(300))
    text: Mapped[str] = mapped_column(Text)
    grades: Mapped[list[int]] = mapped_column(ARRAY(Integer))
    keywords: Mapped[list[str]] = mapped_column(ARRAY(Text))
    scope_page: Mapped[int | None] = mapped_column(Integer)
    scope_quote: Mapped[str | None] = mapped_column(Text)


class OrganizationExamGuideline(Base):
    """Versioned official guidance for constructing written assessments."""

    __tablename__ = "organization_exam_guidelines"
    __table_args__ = (
        UniqueConstraint("organization_id", "number"),
        CheckConstraint("number > 0 AND size > 0"),
        Index(
            "uq_organization_exam_guidelines_active",
            "organization_id",
            unique=True,
            postgresql_where=text("retired_at IS NULL"),
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("governing_organizations.id"), index=True
    )
    number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200))
    source_url: Mapped[str] = mapped_column(String(1000))
    checksum: Mapped[str] = mapped_column(String(64))
    size: Mapped[int] = mapped_column(Integer)
    object_key: Mapped[str] = mapped_column(String(300), unique=True)
    published_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CatalogClassroom(Base):
    __tablename__ = "catalog_classrooms"
    __table_args__ = (
        ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
    )
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organization_academic_items.id"), index=True
    )
    version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("curriculum_document_versions.id"), index=True
    )
