import hashlib
import secrets
import uuid
from datetime import timedelta
from typing import get_args

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.identity_access.auth import CurrentUser
from app.identity_access.models import (
    DirectorAssignment,
    InstitutionMembership,
    InstitutionMembershipRole,
    Role,
    now_utc,
)
from app.tenancy.models import Institution, StaffInvitation
from app.tenancy.repository import (
    audit,
    ensure_profile,
    institution_membership,
    role_by_name,
)
from app.tenancy.schemas import DelegableStaffRole, StaffInvitationIn
from app.tenancy.services.staff_eligibility import (
    is_expired,
    require_single_administrative_center,
)
from app.tenancy.staff_access import (
    ADMIN_ROLES,
    member_roles,
    require_staff_change,
    staff_access,
)


async def invite_staff(
    session: AsyncSession,
    user: CurrentUser,
    institution_id: uuid.UUID,
    data: StaffInvitationIn,
) -> tuple[StaffInvitation, str]:
    async with session.begin():
        access = await staff_access(session, user.id, institution_id, lock=True)
        access.require_invite(data.role_name)
        if user.email and data.email.strip().lower() == user.email.lower():
            raise HTTPException(403, "Self delegation forbidden")
        role = await role_by_name(session, "institution", data.role_name)
        token = secrets.token_urlsafe(32)
        invitation = StaffInvitation(
            institution_id=institution_id,
            email_normalized=data.email.strip().lower(),
            role_id=role.id,
            invited_by=user.id,
            token_hash=hashlib.sha256(token.encode()).hexdigest(),
            expires_at=now_utc() + timedelta(days=7),
        )
        session.add(invitation)
        await session.flush()
        audit(
            session,
            user.id,
            "staff.invited",
            institution_id=institution_id,
            target_id=invitation.id,
        )
    return invitation, token


async def accept_staff(
    session: AsyncSession, user: CurrentUser, token: str
) -> InstitutionMembership:
    async with session.begin():
        if not user.email or not user.email_verified:
            raise HTTPException(403, "Verified email required")
        await ensure_profile(session, user.id, user.email)
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        invitation = await session.scalar(
            select(StaffInvitation)
            .where(StaffInvitation.token_hash == token_hash)
            .with_for_update()
        )
        if (
            invitation is None
            or invitation.status != "pending"
            or is_expired(invitation.expires_at)
        ):
            raise HTTPException(404, "Invitation unavailable")
        if invitation.email_normalized != user.email.lower():
            raise HTTPException(403, "Invitation recipient mismatch")
        if invitation.invited_by == user.id:
            raise HTTPException(403, "Self delegation forbidden")
        role = await session.get(Role, invitation.role_id)
        if (
            role is None
            or role.scope_type != "institution"
            or role.name not in get_args(DelegableStaffRole)
        ):
            raise HTTPException(403, "Role cannot be delegated")
        access = await staff_access(
            session, invitation.invited_by, invitation.institution_id, lock=True
        )
        access.require_invite(role.name)
        institution = await session.get(Institution, invitation.institution_id)
        if institution is None or institution.status not in ("active", "pending_setup"):
            raise HTTPException(409, "Institution unavailable")
        member = await institution_membership(
            session, invitation.institution_id, user.id, lock=True
        )
        if member is not None and member.status != "active":
            raise HTTPException(409, "Invitation cannot restore an inactive membership")
        if role.name in ADMIN_ROLES:
            await require_single_administrative_center(session, user.id, institution.id)
        if member is None:
            member = InstitutionMembership(
                institution_id=invitation.institution_id, user_id=user.id
            )
            session.add(member)
            await session.flush()
        member.status = "active"
        if (
            await session.get(
                InstitutionMembershipRole, (member.id, invitation.role_id)
            )
            is None
        ):
            session.add(
                InstitutionMembershipRole(
                    membership_id=member.id,
                    role_id=invitation.role_id,
                    granted_by=invitation.invited_by,
                )
            )
        invitation.status = "accepted"
        audit(
            session,
            user.id,
            "staff.accepted",
            institution_id=invitation.institution_id,
            target_id=member.id,
        )
    return member


async def revoke_staff(
    session: AsyncSession,
    user: CurrentUser,
    institution_id: uuid.UUID,
    membership_id: uuid.UUID,
) -> InstitutionMembership:
    async with session.begin():
        access = await staff_access(session, user.id, institution_id, lock=True)
        if not access.central and "staff:revoke" not in access.local:
            raise HTTPException(403, "Permission denied")
        member = await session.scalar(
            select(InstitutionMembership)
            .where(
                InstitutionMembership.id == membership_id,
                InstitutionMembership.institution_id == institution_id,
            )
            .with_for_update()
        )
        if member is None:
            raise HTTPException(404, "Membership unavailable")
        active_director = await session.scalar(
            select(DirectorAssignment.id).where(
                DirectorAssignment.institution_id == institution_id,
                DirectorAssignment.membership_id == member.id,
                DirectorAssignment.ends_at.is_(None),
            )
        )
        if active_director:
            raise HTTPException(409, "Director requires formal transfer")
        await require_staff_change(session, access, member, "staff:revoke")
        if member.user_id == user.id:
            raise HTTPException(403, "Self revocation forbidden")
        member.status = "revoked"
        audit(
            session,
            user.id,
            "staff.revoked",
            institution_id=institution_id,
            target_id=member.id,
        )
    return member


async def change_staff_status(
    session: AsyncSession,
    user: CurrentUser,
    institution_id: uuid.UUID,
    membership_id: uuid.UUID,
    status: str,
) -> InstitutionMembership:
    async with session.begin():
        access = await staff_access(session, user.id, institution_id, lock=True)
        permission = "staff:revoke" if status == "suspended" else "staff:invite"
        if not access.central and permission not in access.local:
            raise HTTPException(403, "Permission denied")
        member = await session.scalar(
            select(InstitutionMembership)
            .where(
                InstitutionMembership.id == membership_id,
                InstitutionMembership.institution_id == institution_id,
            )
            .with_for_update()
        )
        if member is None or member.status not in ("active", "suspended"):
            raise HTTPException(404, "Membership unavailable")
        if member.user_id == user.id:
            raise HTTPException(403, "Self status change forbidden")
        active_director = await session.scalar(
            select(DirectorAssignment.id).where(
                DirectorAssignment.institution_id == institution_id,
                DirectorAssignment.membership_id == member.id,
                DirectorAssignment.ends_at.is_(None),
            )
        )
        if active_director:
            raise HTTPException(409, "Director requires formal transfer")
        await require_staff_change(session, access, member, permission)
        if status == "active" and ADMIN_ROLES.intersection(
            await member_roles(session, member.id)
        ):
            await require_single_administrative_center(
                session, member.user_id, institution_id
            )
        member.status = status
        audit(
            session,
            user.id,
            f"staff.{status}",
            institution_id=institution_id,
            target_id=membership_id,
        )
    return member
