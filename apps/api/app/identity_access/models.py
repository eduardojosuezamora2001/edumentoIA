import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.database import Base


def now_utc() -> datetime:
    return datetime.now(UTC)


class Profile(Base):
    __tablename__ = "profiles"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    email: Mapped[str | None] = mapped_column(String(320))
    display_name: Mapped[str | None] = mapped_column(String(160))
    avatar_key: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class Role(Base):
    __tablename__ = "roles"
    __table_args__ = (
        UniqueConstraint("scope_type", "name"),
        CheckConstraint("scope_type IN ('platform','organization','institution')"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    scope_type: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(60))


class RolePermission(Base):
    __tablename__ = "role_permissions"
    role_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True
    )
    permission: Mapped[str] = mapped_column(String(80), primary_key=True)


class PlatformMembership(Base):
    __tablename__ = "platform_memberships"
    __table_args__ = (CheckConstraint("status IN ('active','suspended','revoked')"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("profiles.id"), unique=True
    )
    status: Mapped[str] = mapped_column(String(20), default="active")
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PlatformMembershipRole(Base):
    __tablename__ = "platform_membership_roles"
    membership_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("platform_memberships.id", ondelete="CASCADE"),
        primary_key=True,
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("roles.id"), primary_key=True
    )


class OrganizationMembership(Base):
    __tablename__ = "organization_memberships"
    __table_args__ = (
        CheckConstraint("status IN ('active','suspended','revoked')"),
        UniqueConstraint("organization_id", "user_id"),
        UniqueConstraint("id", "organization_id", name="uq_org_membership_owner"),
        Index("ix_org_memberships_user", "user_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("governing_organizations.id")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    status: Mapped[str] = mapped_column(String(20), default="active")
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    jurisdiction: Mapped[str | None] = mapped_column(String(100))
    verified_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )
    evidence_ref: Mapped[str | None] = mapped_column(String(1000))


class OrganizationMembershipRole(Base):
    __tablename__ = "organization_membership_roles"
    membership_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("organization_memberships.id", ondelete="CASCADE"),
        primary_key=True,
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("roles.id"), primary_key=True
    )


class InstitutionMembership(Base):
    __tablename__ = "institution_memberships"
    __table_args__ = (
        CheckConstraint("status IN ('invited','active','suspended','revoked')"),
        UniqueConstraint("institution_id", "user_id"),
        UniqueConstraint("id", "institution_id"),
        Index("ix_institution_memberships_user", "user_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    status: Mapped[str] = mapped_column(String(20), default="active")


class InstitutionMembershipRole(Base):
    __tablename__ = "institution_membership_roles"
    membership_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("institution_memberships.id", ondelete="CASCADE"),
        primary_key=True,
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("roles.id"), primary_key=True
    )
    granted_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )


class DirectorAssignment(Base):
    __tablename__ = "institution_director_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["membership_id", "institution_id"],
            ["institution_memberships.id", "institution_memberships.institution_id"],
        ),
        Index(
            "ix_director_active",
            "institution_id",
            unique=True,
            postgresql_where=text("ends_at IS NULL"),
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id")
    )
    membership_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    appointed_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))


class BrowserSession(Base):
    __tablename__ = "browser_sessions"
    __table_args__ = (
        Index("ix_browser_sessions_expiry", "expires_at"),
        {"schema": "public"},
    )

    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    access_token: Mapped[str] = mapped_column(Text)
    refresh_token: Mapped[str] = mapped_column(Text)
    refresh_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    idle_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))
