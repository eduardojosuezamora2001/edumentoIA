import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.database import Base
from app.identity_access.models import now_utc


class GradeScheme(Base):
    __tablename__ = "grade_schemes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["offering_id", "institution_id"],
            ["course_offerings.id", "course_offerings.institution_id"],
        ),
        UniqueConstraint("offering_id"),
        UniqueConstraint("id", "institution_id"),
        CheckConstraint("status IN ('draft','active')"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    offering_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    name: Mapped[str] = mapped_column(String(160))
    status: Mapped[str] = mapped_column(String(20), default="draft")
    created_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class GradeCategory(Base):
    __tablename__ = "grade_categories"
    __table_args__ = (
        ForeignKeyConstraint(
            ["scheme_id", "institution_id"],
            ["grade_schemes.id", "grade_schemes.institution_id"],
        ),
        UniqueConstraint("id", "institution_id"),
        UniqueConstraint("scheme_id", "name"),
        CheckConstraint("weight > 0 AND weight <= 100"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    scheme_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    name: Mapped[str] = mapped_column(String(120))
    weight: Mapped[Decimal] = mapped_column(Numeric(5, 2))


class GradeItem(Base):
    __tablename__ = "grade_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
        ForeignKeyConstraint(
            ["activity_id", "institution_id"],
            ["classroom_activities.id", "classroom_activities.institution_id"],
        ),
        ForeignKeyConstraint(
            ["category_id", "institution_id"],
            ["grade_categories.id", "grade_categories.institution_id"],
        ),
        UniqueConstraint("activity_id"),
        UniqueConstraint("id", "group_id", "institution_id"),
        CheckConstraint("max_points > 0"),
        Index("ix_grade_items_group", "group_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    activity_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    category_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    max_points: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    created_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class GradeEntry(Base):
    __tablename__ = "grade_entries"
    __table_args__ = (
        ForeignKeyConstraint(
            ["item_id", "group_id", "institution_id"],
            ["grade_items.id", "grade_items.group_id", "grade_items.institution_id"],
        ),
        ForeignKeyConstraint(
            ["enrollment_id", "group_id", "institution_id"],
            ["enrollments.id", "enrollments.group_id", "enrollments.institution_id"],
        ),
        UniqueConstraint("item_id", "enrollment_id"),
        UniqueConstraint("id", "institution_id"),
        CheckConstraint("points >= 0"),
        CheckConstraint("status IN ('draft','published')"),
        CheckConstraint("source IN ('manual','assessment')"),
        Index("ix_grade_entries_enrollment", "enrollment_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    item_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    enrollment_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    points: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    status: Mapped[str] = mapped_column(String(20), default="draft")
    source: Mapped[str] = mapped_column(String(20))
    source_attempt_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("assessment_attempts.id")
    )
    comment: Mapped[str] = mapped_column(String(1000), default="")
    recorded_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class GradeRevision(Base):
    __tablename__ = "grade_revisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["entry_id", "institution_id"],
            ["grade_entries.id", "grade_entries.institution_id"],
        ),
        Index("ix_grade_revisions_entry", "entry_id", "changed_at"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    entry_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    old_points: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    new_points: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    old_status: Mapped[str] = mapped_column(String(20))
    new_status: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str] = mapped_column(String(500))
    old_payload: Mapped[dict] = mapped_column(JSON)
    new_payload: Mapped[dict] = mapped_column(JSON)
    changed_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class GroupClosure(Base):
    __tablename__ = "gradebook_closures"
    __table_args__ = (
        ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
        UniqueConstraint("group_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    closed_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    closed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class GradeRectification(Base):
    __tablename__ = "grade_rectifications"
    __table_args__ = (
        ForeignKeyConstraint(
            ["entry_id", "institution_id"],
            ["grade_entries.id", "grade_entries.institution_id"],
        ),
        CheckConstraint("proposed_points >= 0"),
        CheckConstraint("status IN ('requested','approved','rejected','executed')"),
        Index("ix_grade_rectifications_entry", "entry_id", "status"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    entry_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    proposed_points: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    reason: Mapped[str] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(20), default="requested")
    requested_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    executed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
