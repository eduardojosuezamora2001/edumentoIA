import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.database import Base
from app.identity_access.models import now_utc


class GenerationJob(Base):
    __tablename__ = "question_generation_jobs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
        UniqueConstraint("owner_id", "request_id"),
        CheckConstraint("status IN ('queued','running','ready','failed')"),
        Index("ix_question_generation_claim", "status", "next_run"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("profiles.id"), index=True
    )
    request_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    request: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="queued")
    results: Mapped[list] = mapped_column(JSON, default=list)
    usage: Mapped[dict] = mapped_column(JSON, default=dict)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_run: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lease_token: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    error_code: Mapped[str | None] = mapped_column(String(60))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class Participant(Base):
    __tablename__ = "classroom_participants"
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
        CheckConstraint("status IN ('active','revoked')"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    membership_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    team_key: Mapped[str | None] = mapped_column(String(80))


class Question(Base):
    __tablename__ = "question_versions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["subject_id", "institution_id"], ["subjects.id", "subjects.institution_id"]
        ),
        UniqueConstraint("id", "institution_id"),
        UniqueConstraint("family_id", "version"),
        CheckConstraint("version > 0"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id"), index=True
    )
    family_id: Mapped[uuid.UUID] = mapped_column(Uuid, default=uuid.uuid4)
    subject_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    author_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    # A version is append-only. Answers are never included in student contracts.
    content: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class Activity(Base):
    __tablename__ = "classroom_activities"
    __table_args__ = (
        ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
        UniqueConstraint("id", "institution_id"),
        CheckConstraint("status IN ('draft','published','closed')"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    author_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    status: Mapped[str] = mapped_column(String(20), default="draft")
    revision: Mapped[int] = mapped_column(Integer, default=1)
    content: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class ActivityRevision(Base):
    __tablename__ = "activity_revisions"
    __table_args__ = (UniqueConstraint("activity_id", "revision"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    activity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("classroom_activities.id"), index=True
    )
    revision: Mapped[int] = mapped_column(Integer)
    content: Mapped[dict] = mapped_column(JSON)
    actor_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class Submission(Base):
    __tablename__ = "activity_submissions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["activity_id", "institution_id"],
            ["classroom_activities.id", "classroom_activities.institution_id"],
        ),
        UniqueConstraint("activity_id", "owner_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    activity_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    content: Mapped[dict] = mapped_column(JSON)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class Attachment(Base):
    __tablename__ = "classroom_attachments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["activity_id", "institution_id"],
            ["classroom_activities.id", "classroom_activities.institution_id"],
        ),
        CheckConstraint("size > 0 AND size <= 10485760"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    activity_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    uploader_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    name: Mapped[str] = mapped_column(String(200))
    object_key: Mapped[str] = mapped_column(String(300), unique=True)
    mime: Mapped[str] = mapped_column(String(80))
    size: Mapped[int] = mapped_column(Integer)
    purpose: Mapped[str] = mapped_column(String(20))


class Attempt(Base):
    __tablename__ = "assessment_attempts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["activity_id", "institution_id"],
            ["classroom_activities.id", "classroom_activities.institution_id"],
        ),
        UniqueConstraint("id", "institution_id"),
        UniqueConstraint("activity_id", "student_id", "number"),
        CheckConstraint("number > 0"),
        CheckConstraint("status IN ('in_progress','submitted','graded','released')"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    activity_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("profiles.id"), index=True
    )
    number: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="in_progress")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revision: Mapped[int] = mapped_column(Integer, default=0)
    answers: Mapped[dict] = mapped_column(JSON, default=dict)
    grades: Mapped[dict] = mapped_column(JSON, default=dict)
