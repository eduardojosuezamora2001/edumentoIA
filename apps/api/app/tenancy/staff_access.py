import uuid
from dataclasses import dataclass
from typing import get_args

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.identity_access.models import (
    DirectorAssignment,
    InstitutionMembership,
    InstitutionMembershipRole,
    Profile,
    Role,
    RolePermission,
)
from app.tenancy.models import Institution
from app.tenancy.schemas import DelegableStaffRole, StaffOut
from app.tenancy.territorial_models import TerritorialGrant
from app.tenancy.territorial_policy import grants_query

CENTRAL_ADMIN_PERMISSION = "mep:manage_institution_admin"
ADMIN_ROLES = {"administrator", "director"}


@dataclass(frozen=True)
class StaffAccess:
    local: frozenset[str]
    central: bool

    @property
    def invite_roles(self) -> list[DelegableStaffRole]:
        if "staff:invite" in self.local:
            return list(get_args(DelegableStaffRole))
        return ["administrator"] if self.central else []

    def require_invite(self, role: str) -> None:
        if role not in self.invite_roles:
            raise HTTPException(403, "This staff role cannot be invited in your scope")

    def can_change(self, permission: str, roles: set[str]) -> bool:
        return permission in self.local or (self.central and roles == {"administrator"})


async def staff_access(
    session: AsyncSession,
    user_id: uuid.UUID,
    institution_id: uuid.UUID,
    *,
    lock: bool = False,
) -> StaffAccess:
    query = select(Institution).where(Institution.id == institution_id)
    institution = await session.scalar(query.with_for_update() if lock else query)
    if institution is None or institution.status not in ("active", "pending_setup"):
        raise HTTPException(404, "Institution unavailable")
    local = frozenset(
        await session.scalars(
            select(RolePermission.permission)
            .select_from(InstitutionMembership)
            .join(
                InstitutionMembershipRole,
                InstitutionMembershipRole.membership_id == InstitutionMembership.id,
            )
            .join(Role, Role.id == InstitutionMembershipRole.role_id)
            .join(RolePermission, RolePermission.role_id == Role.id)
            .where(
                InstitutionMembership.institution_id == institution_id,
                InstitutionMembership.user_id == user_id,
                InstitutionMembership.status == "active",
                Role.scope_type == "institution",
                RolePermission.permission.in_(
                    ("staff:read", "staff:invite", "staff:revoke")
                ),
            ),
        )
    )
    grant = grants_query(user_id, CENTRAL_ADMIN_PERMISSION).where(
        TerritorialGrant.organization_id == institution.governing_organization_id,
        TerritorialGrant.profile == "mep_central",
    )
    central = (
        await session.scalar(
            grant.with_for_update(read=True, of=TerritorialGrant) if lock else grant
        )
        is not None
    )
    if not local and not central:
        raise HTTPException(403, "Permission denied")
    return StaffAccess(local=local, central=central)


async def member_roles(session: AsyncSession, membership_id: uuid.UUID) -> set[str]:
    return set(
        await session.scalars(
            select(Role.name)
            .join(
                InstitutionMembershipRole,
                InstitutionMembershipRole.role_id == Role.id,
            )
            .where(
                InstitutionMembershipRole.membership_id == membership_id,
                Role.scope_type == "institution",
            )
        )
    )


async def require_staff_change(
    session: AsyncSession,
    access: StaffAccess,
    member: InstitutionMembership,
    permission: str,
) -> None:
    if permission in access.local:
        return
    if not access.can_change(permission, await member_roles(session, member.id)):
        raise HTTPException(
            403,
            "Only administrative memberships without additional roles can be managed centrally",
        )


async def list_staff_members(
    session: AsyncSession, user_id: uuid.UUID, institution_id: uuid.UUID
) -> list[StaffOut]:
    access = await staff_access(session, user_id, institution_id)
    if "staff:read" not in access.local and not access.central:
        raise HTTPException(403, "Permission denied")
    local_read = "staff:read" in access.local
    director = await session.scalar(
        select(DirectorAssignment.membership_id).where(
            DirectorAssignment.institution_id == institution_id,
            DirectorAssignment.ends_at.is_(None),
        )
    )
    query = select(
        InstitutionMembership, Profile.email, Profile.display_name, Role.name
    )
    query = (
        query.join(Profile, Profile.id == InstitutionMembership.user_id)
        .outerjoin(
            InstitutionMembershipRole,
            InstitutionMembershipRole.membership_id == InstitutionMembership.id,
        )
        .outerjoin(Role, Role.id == InstitutionMembershipRole.role_id)
        .where(InstitutionMembership.institution_id == institution_id)
    )
    if not local_read:
        admin_memberships = (
            select(InstitutionMembershipRole.membership_id)
            .join(
                Role,
                Role.id == InstitutionMembershipRole.role_id,
            )
            .where(Role.scope_type == "institution", Role.name.in_(ADMIN_ROLES))
        )
        query = query.where(InstitutionMembership.id.in_(admin_memberships))
    members = (
        await session.execute(
            query.order_by(Profile.email, InstitutionMembership.id, Role.name)
        )
    ).all()
    by_id = {}
    for member, email, display_name, role in members:
        if member.id not in by_id:
            by_id[member.id] = (member, email, display_name, set())
        if role:
            by_id[member.id][3].add(role)
    result = []
    for member, email, display_name, roles in by_id.values():
        if not local_read and not roles.intersection(ADMIN_ROLES):
            continue
        mutable = member.id != director and member.user_id != user_id
        can_remove = mutable and access.can_change("staff:revoke", roles)
        result.append(
            StaffOut(
                id=member.id,
                user_id=member.user_id,
                display_name=display_name,
                status=member.status,
                email=email if roles.intersection(ADMIN_ROLES) else None,
                roles=sorted(roles if local_read else roles.intersection(ADMIN_ROLES)),
                can_suspend=can_remove and member.status == "active",
                can_revoke=can_remove and member.status in ("active", "suspended"),
                can_reactivate=mutable
                and member.status == "suspended"
                and access.can_change("staff:invite", roles),
            )
        )
    return result
