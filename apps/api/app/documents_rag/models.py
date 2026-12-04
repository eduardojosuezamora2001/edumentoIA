import uuid
from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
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
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.database import Base
from app.identity_access.models import now_utc

DIMENSIONS = 1536


class Document(Base):
    __tablename__ = "curriculum_documents"
    __table_args__ = (
        UniqueConstraint("id", "institution_id"),
        ForeignKeyConstraint(
            ["subject_id", "institution_id"], ["subjects.id", "subjects.institution_id"]
        ),
        ForeignKeyConstraint(
            ["program_id", "institution_id"],
            ["education_programs.id", "education_programs.institution_id"],
        ),
        ForeignKeyConstraint(
            ["level_id", "program_id", "institution_id"],
            [
                "program_levels.id",
                "program_levels.program_id",
                "program_levels.institution_id",
            ],
        ),
        CheckConstraint("scope IN ('personal','institutional','official')"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id"), index=True
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    title: Mapped[str] = mapped_column(String(200))
    scope: Mapped[str] = mapped_column(String(20))
    provenance: Mapped[str] = mapped_column(String(2000))
    license: Mapped[str] = mapped_column(String(1000))
    program_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    level_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    subject_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class Version(Base):
    __tablename__ = "curriculum_document_versions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "institution_id"],
            ["curriculum_documents.id", "curriculum_documents.institution_id"],
        ),
        UniqueConstraint("document_id", "number"),
        UniqueConstraint("document_id", "checksum"),
        UniqueConstraint("id", "institution_id"),
        CheckConstraint(
            "status IN ('uploaded','processing','awaiting_review','approved','published','rejected','failed')"
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    document_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    number: Mapped[int] = mapped_column(Integer)
    revision: Mapped[int] = mapped_column(Integer, default=0)
    checksum: Mapped[str] = mapped_column(String(64))
    object_key: Mapped[str] = mapped_column(String(300), unique=True)
    size: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(30), default="uploaded")
    proposal: Mapped[dict] = mapped_column(JSON, default=dict)
    pages: Mapped[int] = mapped_column(Integer, default=0)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class Job(Base):
    __tablename__ = "document_processing_jobs"
    __table_args__ = (
        UniqueConstraint("version_id"),
        CheckConstraint("status IN ('queued','running','done','failed')"),
        CheckConstraint(
            "processing_mode IN ('ingest','scope_review')", name="ck_document_job_mode"
        ),
        Index("ix_document_jobs_claim", "status", "next_run"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("curriculum_document_versions.id")
    )
    status: Mapped[str] = mapped_column(String(20), default="queued")
    processing_mode: Mapped[str] = mapped_column(String(20), server_default="ingest")
    scope_requested_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    next_run: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lease_token: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    error_code: Mapped[str | None] = mapped_column(String(80))
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)


class Chunk(Base):
    __tablename__ = "document_chunks"
    __table_args__ = (
        UniqueConstraint("version_id", "ordinal"),
        UniqueConstraint("id", "version_id", name="uq_chunk_version_scope"),
        CheckConstraint("page > 0"),
        Index(
            "ix_chunks_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("curriculum_document_versions.id"), index=True
    )
    ordinal: Mapped[int] = mapped_column(Integer)
    page: Mapped[int] = mapped_column(Integer)
    section: Mapped[str] = mapped_column(String(300))
    text: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(String(200))
    embedding: Mapped[list[float]] = mapped_column(Vector(DIMENSIONS))


class Adoption(Base):
    __tablename__ = "curriculum_adoptions"
    __table_args__ = (UniqueConstraint("institution_id", "version_id"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id"), index=True
    )
    version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("curriculum_document_versions.id"), index=True
    )
    actor_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))


class Curriculum(Base):
    __tablename__ = "academic_curricula"
    __table_args__ = (
        UniqueConstraint("id", "institution_id"),
        UniqueConstraint("institution_id", "code"),
        CheckConstraint(
            "kind IN ('curriculum','institutional_plan')",
            name="ck_academic_curriculum_kind",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    code: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(24))


class CurriculumEdition(Base):
    __tablename__ = "academic_curriculum_editions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["curriculum_id", "institution_id"],
            ["academic_curricula.id", "academic_curricula.institution_id"],
        ),
        UniqueConstraint("id", "institution_id"),
        UniqueConstraint("curriculum_id", "number"),
        CheckConstraint("number > 0", name="ck_curriculum_edition_number"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    curriculum_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    number: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )


class CurriculumSource(Base):
    __tablename__ = "academic_curriculum_sources"
    __table_args__ = (
        ForeignKeyConstraint(
            ["edition_id", "institution_id"],
            [
                "academic_curriculum_editions.id",
                "academic_curriculum_editions.institution_id",
            ],
        ),
        UniqueConstraint("edition_id", "version_id", "institution_id"),
        Index("ix_academic_curriculum_source_version", "version_id"),
    )
    edition_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("curriculum_document_versions.id"), primary_key=True
    )
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid)


class CurriculumScope(Base):
    __tablename__ = "academic_curriculum_scopes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["edition_id", "version_id", "institution_id"],
            [
                "academic_curriculum_sources.edition_id",
                "academic_curriculum_sources.version_id",
                "academic_curriculum_sources.institution_id",
            ],
        ),
        ForeignKeyConstraint(
            ["chunk_id", "version_id"],
            ["document_chunks.id", "document_chunks.version_id"],
        ),
        ForeignKeyConstraint(
            ["program_id", "institution_id"],
            ["education_programs.id", "education_programs.institution_id"],
        ),
        ForeignKeyConstraint(
            ["subject_id", "institution_id"], ["subjects.id", "subjects.institution_id"]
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
            ["cycle_id", "program_id", "institution_id"],
            [
                "education_cycles.id",
                "education_cycles.program_id",
                "education_cycles.institution_id",
            ],
        ),
        CheckConstraint(
            "level_id IS NULL OR cycle_id IS NULL", name="ck_curriculum_scope_one_layer"
        ),
        CheckConstraint(
            "basis IN ('explicit','adaptation')", name="ck_curriculum_scope_basis"
        ),
        Index(
            "ix_curriculum_scope_context",
            "edition_id",
            "program_id",
            "subject_id",
            "level_id",
            "cycle_id",
        ),
        Index("ix_curriculum_scope_chunk", "chunk_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    edition_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    version_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    chunk_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    program_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    subject_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    level_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    cycle_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    basis: Mapped[str] = mapped_column(String(16))
    evidence: Mapped[str] = mapped_column(String(1500))


class CurriculumAssignment(Base):
    __tablename__ = "academic_curriculum_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["edition_id", "institution_id"],
            [
                "academic_curriculum_editions.id",
                "academic_curriculum_editions.institution_id",
            ],
        ),
        ForeignKeyConstraint(
            ["program_id", "institution_id"],
            ["education_programs.id", "education_programs.institution_id"],
        ),
        ForeignKeyConstraint(
            ["subject_id", "institution_id"], ["subjects.id", "subjects.institution_id"]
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
            ["offering_id", "institution_id"],
            ["course_offerings.id", "course_offerings.institution_id"],
        ),
        ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
        CheckConstraint(
            "ends_on IS NULL OR ends_on > starts_on",
            name="ck_curriculum_assignment_dates",
        ),
        Index(
            "ix_curriculum_assignment_context",
            "institution_id",
            "program_id",
            "starts_on",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    edition_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    program_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    subject_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    level_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    offering_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    group_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date | None] = mapped_column(Date)
    assigned_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))


class Conversation(Base):
    __tablename__ = "rag_conversations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
            name="fk_rag_conversation_group",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id"), index=True
    )
    group_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("profiles.id"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class Message(Base):
    __tablename__ = "rag_messages"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("rag_conversations.id"), index=True
    )
    prompt: Mapped[str] = mapped_column(Text)
    response: Mapped[dict] = mapped_column(JSON)
    usage: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class Plan(Base):
    __tablename__ = "lesson_plans"
    __table_args__ = (
        ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
        UniqueConstraint("id", "institution_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    revision: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(20), default="draft")


class PlanRevision(Base):
    __tablename__ = "lesson_plan_revisions"
    __table_args__ = (UniqueConstraint("plan_id", "revision"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    plan_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("lesson_plans.id"), index=True
    )
    revision: Mapped[int] = mapped_column(Integer)
    content: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class PlanApplication(Base):
    __tablename__ = "lesson_plan_applications"
    __table_args__ = (
        ForeignKeyConstraint(
            ["plan_id", "institution_id"],
            ["lesson_plans.id", "lesson_plans.institution_id"],
        ),
        ForeignKeyConstraint(
            ["plan_id", "plan_revision"],
            ["lesson_plan_revisions.plan_id", "lesson_plan_revisions.revision"],
        ),
        ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
        UniqueConstraint("plan_id", "plan_revision", "group_id"),
        CheckConstraint(
            "progress BETWEEN 0 AND 100", name="ck_plan_application_progress"
        ),
        Index("ix_plan_application_group", "group_id", "institution_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    plan_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    plan_revision: Mapped[int] = mapped_column(Integer)
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(String(2000), default="")
    revision: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class Usage(Base):
    __tablename__ = "rag_daily_usage"
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id"), primary_key=True
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    calls: Mapped[int] = mapped_column(Integer, default=0)
    reserved_tokens: Mapped[int] = mapped_column(Integer, default=0)
