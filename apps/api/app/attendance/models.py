import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.database import Base
from app.identity_access.models import now_utc


class ClassSession(Base):
    __tablename__ = "class_sessions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
        UniqueConstraint("id", "group_id", "institution_id"),
        UniqueConstraint("group_id", "occurs_on", "label"),
        Index("ix_class_sessions_group_date", "group_id", "occurs_on"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    occurs_on: Mapped[date] = mapped_column(Date)
    label: Mapped[str] = mapped_column(String(100))
    created_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class AttendanceEntry(Base):
    __tablename__ = "attendance_entries"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "group_id", "institution_id"],
            [
                "class_sessions.id",
                "class_sessions.group_id",
                "class_sessions.institution_id",
            ],
        ),
        ForeignKeyConstraint(
            ["enrollment_id", "group_id", "institution_id"],
            ["enrollments.id", "enrollments.group_id", "enrollments.institution_id"],
        ),
        UniqueConstraint("session_id", "enrollment_id"),
        UniqueConstraint("id", "institution_id"),
        CheckConstraint("status IN ('present','absent','late')"),
        Index("ix_attendance_entries_enrollment", "enrollment_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    session_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    enrollment_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    status: Mapped[str] = mapped_column(String(20))
    observation: Mapped[str] = mapped_column(String(500), default="")
    recorded_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class AttendanceRevision(Base):
    __tablename__ = "attendance_revisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["entry_id", "institution_id"],
            ["attendance_entries.id", "attendance_entries.institution_id"],
        ),
        CheckConstraint("old_status IN ('present','absent','late')"),
        CheckConstraint("new_status IN ('present','absent','late')"),
        Index("ix_attendance_revisions_entry", "entry_id", "changed_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    entry_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    old_status: Mapped[str] = mapped_column(String(20))
    new_status: Mapped[str] = mapped_column(String(20))
    old_observation: Mapped[str] = mapped_column(String(500))
    new_observation: Mapped[str] = mapped_column(String(500))
    reason: Mapped[str] = mapped_column(String(500))
    changed_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class AttendanceJustification(Base):
    __tablename__ = "attendance_justifications"
    __table_args__ = (
        ForeignKeyConstraint(
            ["entry_id", "institution_id"],
            ["attendance_entries.id", "attendance_entries.institution_id"],
        ),
        UniqueConstraint("entry_id"),
        CheckConstraint("status IN ('submitted','accepted','rejected')"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    entry_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    reason: Mapped[str] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(20), default="submitted")
    submitted_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
    decided_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_reason: Mapped[str | None] = mapped_column(String(500))
