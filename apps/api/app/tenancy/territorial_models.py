import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.database import Base
from app.identity_access.models import now_utc


class TerritorialGrant(Base):
    __tablename__ = "mep_territorial_grants"
    __table_args__ = (
        ForeignKeyConstraint(
            ["membership_id", "organization_id"],
            ["organization_memberships.id", "organization_memberships.organization_id"],
            name="fk_mep_grant_membership",
        ),
        ForeignKeyConstraint(
            ["regional_directorate_id", "organization_id"],
            [
                "regional_education_directorates.id",
                "regional_education_directorates.organization_id",
            ],
            name="fk_mep_grant_region",
        ),
        ForeignKeyConstraint(
            ["circuit_id", "organization_id"],
            ["educational_circuits.id", "educational_circuits.organization_id"],
            name="fk_mep_grant_circuit",
        ),
        CheckConstraint(
            "(profile = 'mep_central' AND regional_directorate_id IS NULL AND circuit_id IS NULL) OR "
            "(profile = 'mep_regional' AND regional_directorate_id IS NOT NULL AND circuit_id IS NULL) OR "
            "(profile = 'mep_circuit' AND regional_directorate_id IS NULL AND circuit_id IS NOT NULL)",
            name="ck_mep_grant_scope",
        ),
        CheckConstraint("expires_at > starts_at", name="ck_mep_grant_validity"),
        CheckConstraint(
            "(revoked_at IS NULL) = (revoked_by IS NULL)",
            name="ck_mep_grant_revocation",
        ),
        UniqueConstraint("id", "organization_id", name="uq_mep_grant_owner"),
        Index("ix_mep_grant_member", "membership_id", "organization_id"),
        Index("ix_mep_grant_region", "regional_directorate_id", "organization_id"),
        Index("ix_mep_grant_circuit", "circuit_id", "organization_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    membership_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    organization_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    profile: Mapped[str] = mapped_column(String(60))
    regional_directorate_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    circuit_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    granted_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    evidence_ref: Mapped[str] = mapped_column(String(1000))
    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TerritorialProposal(Base):
    __tablename__ = "mep_territorial_proposals"
    __table_args__ = (
        ForeignKeyConstraint(
            ["grant_id", "organization_id"],
            ["mep_territorial_grants.id", "mep_territorial_grants.organization_id"],
            name="fk_mep_proposal_grant",
        ),
        CheckConstraint(
            "kind IN ('register','assign','director')", name="ck_mep_proposal_kind"
        ),
        CheckConstraint(
            "(status = 'pending' AND resolved_by IS NULL AND resolved_at IS NULL AND result_id IS NULL) OR "
            "(status = 'approved' AND resolved_by IS NOT NULL AND resolved_at IS NOT NULL AND result_id IS NOT NULL) OR "
            "(status = 'rejected' AND resolved_by IS NOT NULL AND resolved_at IS NOT NULL AND result_id IS NULL)",
            name="ck_mep_proposal_resolution",
        ),
        Index("ix_mep_proposal_queue", "organization_id", "status", "created_at"),
        Index("ix_mep_proposal_grant", "grant_id", "organization_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    grant_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    kind: Mapped[str] = mapped_column(String(20))
    payload: Mapped[dict] = mapped_column(JSONB)
    origin_assignment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("institution_circuit_assignments.id")
    )
    status: Mapped[str] = mapped_column(String(20), default="pending")
    reason: Mapped[str] = mapped_column(String(1000))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )
    resolution_reason: Mapped[str | None] = mapped_column(String(1000))
    result_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
