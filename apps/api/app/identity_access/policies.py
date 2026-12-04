import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    OrganizationMembership,
    OrganizationMembershipRole,
    PlatformMembership,
    PlatformMembershipRole,
    Role,
    RolePermission,
)
from app.tenancy.models import GoverningOrganization, Institution

SCOPE_NOT_APPLICABLE = object()


async def require_platform(
    session: AsyncSession, user_id: uuid.UUID, permission: str
) -> None:
    query = (
        select(PlatformMembership.id)
        .join(
            PlatformMembershipRole,
            PlatformMembershipRole.membership_id == PlatformMembership.id,
        )
        .join(Role, Role.id == PlatformMembershipRole.role_id)
        .join(RolePermission, RolePermission.role_id == Role.id)
        .where(
            PlatformMembership.user_id == user_id,
            PlatformMembership.status == "active",
            PlatformMembership.verified_at.is_not(None),
            Role.scope_type == "platform",
            RolePermission.permission == permission,
        )
    )
    if await session.scalar(query) is None:
        raise HTTPException(403, "Permission denied")


def organization_permission_query(user_id: uuid.UUID, permission: str):
    return (
        select(OrganizationMembership.id)
        .join(
            GoverningOrganization,
            GoverningOrganization.id == OrganizationMembership.organization_id,
        )
        .join(
            OrganizationMembershipRole,
            OrganizationMembershipRole.membership_id == OrganizationMembership.id,
        )
        .join(Role, Role.id == OrganizationMembershipRole.role_id)
        .join(RolePermission, RolePermission.role_id == Role.id)
        .where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.status == "active",
            OrganizationMembership.verified_at.is_not(None),
            GoverningOrganization.status == "active",
            Role.scope_type == "organization",
            RolePermission.permission == permission,
        )
    )


async def require_organization(
    session: AsyncSession,
    user_id: uuid.UUID,
    organization_id: uuid.UUID,
    permission: str,
    jurisdiction: str | None | object = SCOPE_NOT_APPLICABLE,
) -> None:
    query = organization_permission_query(user_id, permission).where(
        OrganizationMembership.organization_id == organization_id
    )
    memberships = (await session.scalars(query)).all()
    if not memberships:
        raise HTTPException(403, "Permission denied")
    if jurisdiction is not SCOPE_NOT_APPLICABLE:
        membership = await session.get(OrganizationMembership, memberships[0])
        if (
            membership
            and membership.jurisdiction is not None
            and membership.jurisdiction != jurisdiction
        ):
            raise HTTPException(403, "Outside delegated jurisdiction")


async def require_institution(
    session: AsyncSession,
    user_id: uuid.UUID,
    institution_id: uuid.UUID,
    permission: str,
) -> InstitutionMembership:
    institution = await session.get(Institution, institution_id)
    if institution is None or institution.status not in ("active", "pending_setup"):
        raise HTTPException(404, "Institution unavailable")
    query = (
        select(InstitutionMembership)
        .join(
            InstitutionMembershipRole,
            InstitutionMembershipRole.membership_id == InstitutionMembership.id,
        )
        .join(Role, Role.id == InstitutionMembershipRole.role_id)
        .join(RolePermission, RolePermission.role_id == Role.id)
        .where(
            InstitutionMembership.user_id == user_id,
            InstitutionMembership.institution_id == institution_id,
            InstitutionMembership.status == "active",
            Role.scope_type == "institution",
            RolePermission.permission == permission,
        )
    )
    membership = await session.scalar(query)
    if membership is None:
        raise HTTPException(403, "Permission denied")
    return membership
