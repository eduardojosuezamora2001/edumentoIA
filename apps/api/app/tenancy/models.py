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
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.database import Base
from app.identity_access.models import now_utc


class GoverningOrganization(Base):
    __tablename__ = "governing_organizations"
    __table_args__ = (
        CheckConstraint("organization_type IN ('MEP','INA','PRIVATE','OTHER')"),
        CheckConstraint("status IN ('pending_verification','active','suspended')"),
        UniqueConstraint("id", "organization_type", name="uq_organization_id_type"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200))
    evidence_ref: Mapped[str] = mapped_column(String(1000))
    organization_type: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(30), default="pending_verification")
    verified_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class Institution(Base):
    __tablename__ = "institutions"
    __table_args__ = (
        CheckConstraint("status IN ('pending_setup','active','suspended','archived')"),
        UniqueConstraint("governing_organization_id", "official_code"),
        UniqueConstraint("governing_organization_id", "creation_key"),
        UniqueConstraint(
            "id", "governing_organization_id", name="uq_institution_id_organization"
        ),
        Index(
            "ix_institutions_organization_status", "governing_organization_id", "status"
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    governing_organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("governing_organizations.id")
    )
    name: Mapped[str] = mapped_column(String(200))
    institution_type: Mapped[str] = mapped_column(String(80))
    official_code: Mapped[str | None] = mapped_column(String(80))
    creation_key: Mapped[uuid.UUID] = mapped_column(Uuid)
    jurisdiction: Mapped[str | None] = mapped_column(String(100))
    map_coordinates: Mapped[str | None] = mapped_column(String(64))
    province: Mapped[str | None] = mapped_column(String(100))
    canton: Mapped[str | None] = mapped_column(String(100))
    district: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(20), default="pending_setup")
    created_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class RegionalEducationDirectorate(Base):
    __tablename__ = "regional_education_directorates"
    __table_args__ = (
        CheckConstraint(
            "organization_type = 'MEP'", name="ck_regional_directorate_mep"
        ),
        ForeignKeyConstraint(
            ["organization_id", "organization_type"],
            ["governing_organizations.id", "governing_organizations.organization_type"],
            name="fk_regional_directorate_mep",
        ),
        UniqueConstraint("id", "organization_id", name="uq_regional_directorate_owner"),
        UniqueConstraint(
            "organization_id", "code", name="uq_regional_directorate_code"
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    organization_type: Mapped[str] = mapped_column(String(20), server_default="MEP")
    code: Mapped[str] = mapped_column(String(80))
    name: Mapped[str] = mapped_column(String(200))
    source_ref: Mapped[str | None] = mapped_column(String(1000))
    source_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EducationalCircuit(Base):
    __tablename__ = "educational_circuits"
    __table_args__ = (
        ForeignKeyConstraint(
            ["regional_directorate_id", "organization_id"],
            [
                "regional_education_directorates.id",
                "regional_education_directorates.organization_id",
            ],
            name="fk_educational_circuit_directorate",
        ),
        UniqueConstraint("id", "organization_id", name="uq_educational_circuit_owner"),
        UniqueConstraint(
            "regional_directorate_id", "code", name="uq_educational_circuit_code"
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    regional_directorate_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    code: Mapped[str] = mapped_column(String(80))
    name: Mapped[str] = mapped_column(String(200))
    source_ref: Mapped[str | None] = mapped_column(String(1000))
    source_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class InstitutionCircuitAssignment(Base):
    __tablename__ = "institution_circuit_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["institution_id", "organization_id"],
            ["institutions.id", "institutions.governing_organization_id"],
            name="fk_circuit_assignment_institution",
        ),
        ForeignKeyConstraint(
            ["circuit_id", "organization_id"],
            ["educational_circuits.id", "educational_circuits.organization_id"],
            name="fk_circuit_assignment_circuit",
        ),
        CheckConstraint("ends_at > starts_at", name="ck_circuit_assignment_dates"),
        ExcludeConstraint(
            ("institution_id", "="),
            (func.tstzrange(text("starts_at"), text("ends_at"), "[)"), "&&"),
            name="excl_institution_circuit_period",
        ),
        Index("ix_circuit_assignment_institution", "institution_id", "starts_at"),
        Index("ix_circuit_assignment_circuit", "circuit_id", "organization_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    circuit_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    evidence_ref: Mapped[str | None] = mapped_column(String(1000))


class OrganizationRequest(Base):
    __tablename__ = "organization_requests"
    __table_args__ = (CheckConstraint("status IN ('pending','approved','rejected')"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    requester_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    proposed_name: Mapped[str] = mapped_column(String(200))
    organization_type: Mapped[str] = mapped_column(String(20))
    evidence_ref: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DirectorTransfer(Base):
    __tablename__ = "director_transfer_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('requested','awaiting_acceptance','awaiting_approval','approved','executed','rejected','expired','cancelled')"
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    candidate_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )
    requested_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )
    status: Mapped[str] = mapped_column(String(30), default="awaiting_acceptance")
    reason: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StaffInvitation(Base):
    __tablename__ = "institution_staff_invitations"
    __table_args__ = (
        UniqueConstraint("token_hash"),
        CheckConstraint("status IN ('pending','accepted','expired','revoked')"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    email_normalized: Mapped[str] = mapped_column(String(320))
    role_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("roles.id"))
    invited_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    token_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AuditEvent(Base):
    __tablename__ = "administrative_audit_events"
    __table_args__ = (
        Index("ix_audit_institution_time", "institution_id", "created_at"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    actor_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("governing_organizations.id")
    )
    institution_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    action: Mapped[str] = mapped_column(String(100))
    target_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class MepTeacherOnboarding(Base):
    __tablename__ = "mep_teacher_onboardings"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending_email','email_sent','email_failed','activated')",
            name="ck_mep_teacher_onboarding_status",
        ),
        CheckConstraint(
            "intended_role IN ('teacher', 'administrator', 'director')",
            name="ck_mep_teacher_intended_role",
        ),
        ForeignKeyConstraint(
            ["institution_id", "organization_id"],
            ["institutions.id", "institutions.governing_organization_id"],
            name="fk_mep_teacher_onboarding_institution_owner",
        ),
        UniqueConstraint("organization_id", "identity_normalized"),
        UniqueConstraint("login_email"),
        Index("ix_mep_teacher_onboarding_queue", "organization_id", "created_at"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("governing_organizations.id")
    )
    institution_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    institution_assigned_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )
    created_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    full_name: Mapped[str] = mapped_column(String(160))
    identity_normalized: Mapped[str] = mapped_column(String(40))
    birth_date: Mapped[date] = mapped_column(Date)
    personal_email: Mapped[str] = mapped_column(String(254))
    login_email: Mapped[str] = mapped_column(String(254))
    intended_role: Mapped[str] = mapped_column(String(30), default="teacher")
    status: Mapped[str] = mapped_column(String(20), default="pending_email")
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("profiles.id"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_email_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
