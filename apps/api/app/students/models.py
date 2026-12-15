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
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.database import Base
from app.identity_access.models import now_utc


class AcademicSummaryJob(Base):
    __tablename__ = "student_academic_summary_jobs"
    __table_args__ = (
        CheckConstraint("status IN ('queued','running','ready','failed')"),
        Index("ix_student_summary_claim", "status", "requested_at"),
    )

    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id"), primary_key=True
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("profiles.id"), primary_key=True
    )
    status: Mapped[str] = mapped_column(String(20))
    language: Mapped[str] = mapped_column(String(5))
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lease_token: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    fingerprint: Mapped[str] = mapped_column(String(64))
    result: Mapped[dict | None] = mapped_column(JSON)
    usage: Mapped[dict | None] = mapped_column(JSON)


class Student(Base):
    __tablename__ = "students"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class EnrollmentActivation(Base):
    __tablename__ = "enrollment_activations"
    __table_args__ = (
        UniqueConstraint("id", "institution_id"),
        UniqueConstraint("institution_id", "role", "identity_number"),
        ForeignKeyConstraint(
            ["record_id", "institution_id"],
            [
                "student_institution_records.id",
                "student_institution_records.institution_id",
            ],
        ),
        ForeignKeyConstraint(
            ["guardian_id", "institution_id"],
            ["enrollment_activations.id", "enrollment_activations.institution_id"],
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    batch_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    registrar_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    name: Mapped[str] = mapped_column(String(160))
    identity_number: Mapped[str] = mapped_column(String(40))
    birth_date: Mapped[date | None] = mapped_column(Date)
    role: Mapped[str] = mapped_column(String(10))
    login_email: Mapped[str] = mapped_column(String(254), unique=True)
    contact_email: Mapped[str] = mapped_column(String(254))
    record_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, unique=True)
    guardian_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    relationship: Mapped[str | None] = mapped_column(String(80))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_email_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("profiles.id"))


class StudentInstitutionRecord(Base):
    __tablename__ = "student_institution_records"
    __table_args__ = (
        UniqueConstraint("student_id", "institution_id"),
        UniqueConstraint("id", "institution_id"),
        UniqueConstraint("institution_id", "linked_user_id"),
        CheckConstraint("status IN ('active','inactive','transferred')"),
        Index("ix_student_records_name", "institution_id", "display_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    student_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("students.id"))
    linked_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )
    display_name: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), default="active")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class StudentCredential(Base):
    __tablename__ = "student_credentials"
    __table_args__ = (Index("ix_student_credentials_student", "student_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    student_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("students.id"))
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    title: Mapped[str] = mapped_column(String(200))
    issued_on: Mapped[date] = mapped_column(Date)
    kind: Mapped[str] = mapped_column(String(16))


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("id", "group_id", "institution_id"),
        ForeignKeyConstraint(
            ["record_id", "institution_id"],
            [
                "student_institution_records.id",
                "student_institution_records.institution_id",
            ],
        ),
        ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
        CheckConstraint("status IN ('active','withdrawn','transferred')"),
        CheckConstraint(
            "manual_origin IN ('direct','special')",
            name="ck_enrollment_manual_origin",
        ),
        UniqueConstraint(
            "id", "record_id", "institution_id", name="uq_enrollment_record_scope"
        ),
        Index(
            "ix_enrollments_group_active",
            "group_id",
            postgresql_where=text("status = 'active'"),
        ),
        Index(
            "uq_enrollments_active_record_group",
            "record_id",
            "group_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    record_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    status: Mapped[str] = mapped_column(String(20), default="active")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    manual_origin: Mapped[str | None] = mapped_column(
        String(12).evaluates_none(), server_default=text("'direct'")
    )


class GroupEnrollmentTransfer(Base):
    __tablename__ = "group_enrollment_transfers"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_id", "record_id", "institution_id"],
            ["enrollments.id", "enrollments.record_id", "enrollments.institution_id"],
        ),
        ForeignKeyConstraint(
            ["destination_id", "record_id", "institution_id"],
            ["enrollments.id", "enrollments.record_id", "enrollments.institution_id"],
        ),
        CheckConstraint(
            "source_id <> destination_id", name="ck_group_transfer_distinct"
        ),
        Index("ix_group_transfer_destination", "destination_id"),
    )
    source_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    destination_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    record_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    decided_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    reason: Mapped[str] = mapped_column(String(500))
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SectionMembership(Base):
    __tablename__ = "section_memberships"
    __table_args__ = (
        ForeignKeyConstraint(
            ["record_id", "institution_id"],
            [
                "student_institution_records.id",
                "student_institution_records.institution_id",
            ],
            name="fk_section_membership_student",
        ),
        ForeignKeyConstraint(
            ["section_id", "period_id", "institution_id"],
            [
                "academic_sections.id",
                "academic_sections.period_id",
                "academic_sections.institution_id",
            ],
            name="fk_section_membership_section",
        ),
        ForeignKeyConstraint(
            ["previous_id", "record_id", "institution_id"],
            [
                "section_memberships.id",
                "section_memberships.record_id",
                "section_memberships.institution_id",
            ],
            name="fk_section_membership_previous",
        ),
        UniqueConstraint(
            "id",
            "record_id",
            "institution_id",
            name="uq_section_membership_record_scope",
        ),
        UniqueConstraint("previous_id"),
        CheckConstraint("ended_at >= started_at", name="ck_section_membership_dates"),
        Index(
            "uq_active_section_membership",
            "record_id",
            "period_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL"),
        ),
        Index("ix_section_membership_section", "section_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    record_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    section_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    period_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    previous_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    assigned_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    reason: Mapped[str] = mapped_column(String(500))
    group_choices: Mapped[dict] = mapped_column(JSON)


class SectionEnrollmentOrigin(Base):
    __tablename__ = "section_enrollment_origins"
    __table_args__ = (
        ForeignKeyConstraint(
            ["membership_id", "record_id", "institution_id"],
            [
                "section_memberships.id",
                "section_memberships.record_id",
                "section_memberships.institution_id",
            ],
            name="fk_section_origin_membership",
        ),
        ForeignKeyConstraint(
            ["enrollment_id", "record_id", "institution_id"],
            ["enrollments.id", "enrollments.record_id", "enrollments.institution_id"],
            name="fk_section_origin_enrollment",
        ),
        Index("ix_section_origin_enrollment", "enrollment_id"),
        Index(
            "uq_active_section_origin",
            "membership_id",
            "enrollment_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL"),
        ),
        CheckConstraint("ended_at >= started_at", name="ck_section_origin_dates"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    membership_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    enrollment_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    record_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class GuardianLink(Base):
    __tablename__ = "student_guardian_links"
    __table_args__ = (
        ForeignKeyConstraint(
            ["record_id", "institution_id"],
            [
                "student_institution_records.id",
                "student_institution_records.institution_id",
            ],
        ),
        UniqueConstraint("record_id", "guardian_user_id"),
        CheckConstraint("status IN ('active','revoked')"),
        Index("ix_guardian_links_user", "guardian_user_id", "institution_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    record_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    guardian_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    relationship_type: Mapped[str] = mapped_column(String(80))
    evidence_ref: Mapped[str] = mapped_column(String(1000))
    can_view_attendance: Mapped[bool] = mapped_column(Boolean, default=False)
    can_view_grades: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="active")
    verified_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
    revoked_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class InstitutionTransfer(Base):
    __tablename__ = "student_institution_transfers"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_record_id", "source_id"],
            [
                "student_institution_records.id",
                "student_institution_records.institution_id",
            ],
        ),
        ForeignKeyConstraint(
            ["section_id", "destination_id"],
            ["academic_sections.id", "academic_sections.institution_id"],
        ),
        CheckConstraint("source_id <> destination_id"),
        CheckConstraint(
            "status IN ('requested','awaiting_guardian_confirmation','completed','rejected','cancelled')"
        ),
        Index(
            "uq_student_transfer_open",
            "source_record_id",
            unique=True,
            postgresql_where=text(
                "status IN ('requested','awaiting_guardian_confirmation')"
            ),
        ),
        Index("ix_student_transfer_source", "source_id", "created_at"),
        Index("ix_student_transfer_destination", "destination_id", "created_at"),
        Index("ix_student_transfer_guardian", "guardian_link_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    source_record_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    source_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("institutions.id"))
    destination_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    guardian_link_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("student_guardian_links.id")
    )
    section_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    status: Mapped[str] = mapped_column(String(32), default="requested")
    requested_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    evidence_ref: Mapped[str] = mapped_column(String(1000))
    guardian_phone: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decided_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_note: Mapped[str | None] = mapped_column(String(1500))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StudentRecordRevision(Base):
    __tablename__ = "student_record_revisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["record_id", "institution_id"],
            [
                "student_institution_records.id",
                "student_institution_records.institution_id",
            ],
        ),
        Index("ix_student_record_revisions_record", "record_id", "changed_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    record_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    old_payload: Mapped[dict] = mapped_column(JSON)
    new_payload: Mapped[dict] = mapped_column(JSON)
    reason: Mapped[str] = mapped_column(String(500))
    changed_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class ConductReport(Base):
    __tablename__ = "student_conduct_reports"
    __table_args__ = (
        ForeignKeyConstraint(
            ["record_id", "institution_id"],
            [
                "student_institution_records.id",
                "student_institution_records.institution_id",
            ],
            name="fk_conduct_report_student",
        ),
        Index(
            "ix_conduct_reports_record_created",
            "institution_id",
            "record_id",
            "created_at",
        ),
        CheckConstraint(
            "(category, reference_points) IN (('very_minor', 5), ('minor', 10), ('serious', 20), ('very_serious', 35), ('critical', 50))",
            name="ck_conduct_report_category_points",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    record_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    created_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
    category: Mapped[str] = mapped_column(String(20))
    reference_points: Mapped[int] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(Text)
    proposed_action: Mapped[str | None] = mapped_column(Text)
    subject_name: Mapped[str | None] = mapped_column(Text)
