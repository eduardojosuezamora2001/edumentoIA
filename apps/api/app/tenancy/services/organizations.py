import uuid

from fastapi import HTTPException
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.identity_access.auth import CurrentUser
from app.identity_access.models import (
    OrganizationMembership,
    OrganizationMembershipRole,
    Profile,
    now_utc,
)
from app.identity_access.policies import require_platform
from app.tenancy.models import GoverningOrganization, OrganizationRequest
from app.tenancy.repository import audit, ensure_profile, role_by_name
from app.tenancy.schemas import AuthorityIn, OrganizationIn, OrganizationRequestIn
from app.tenancy.territorial_models import TerritorialGrant


async def request_organization(
    session: AsyncSession, user: CurrentUser, data: OrganizationRequestIn
) -> OrganizationRequest:
    async with session.begin():
        await ensure_profile(session, user.id, user.email)
        request = OrganizationRequest(requester_id=user.id, **data.model_dump())
        session.add(request)
        await session.flush()
        audit(session, user.id, "organization.requested", target_id=request.id)
    return request


async def approve_organization(
    session: AsyncSession, user: CurrentUser, request_id: uuid.UUID
) -> GoverningOrganization:
    async with session.begin():
        await require_platform(session, user.id, "organizations:verify")
        request = await session.scalar(
            select(OrganizationRequest)
            .where(OrganizationRequest.id == request_id)
            .with_for_update()
        )
        if request is None or request.status != "pending":
            raise HTTPException(409, "Request not pending")
        if request.requester_id == user.id:
            raise HTTPException(403, "Self approval forbidden")
        organization = GoverningOrganization(
            name=request.proposed_name,
            evidence_ref=request.evidence_ref,
            organization_type=request.organization_type,
            status="active",
            verified_by=user.id,
            verified_at=now_utc(),
        )
        session.add(organization)
        await session.flush()
        request.status = "approved"
        request.reviewed_by = user.id
        request.reviewed_at = now_utc()
        audit(
            session,
            user.id,
            "organization.verified",
            organization_id=organization.id,
            target_id=request.id,
        )
    return organization


async def reject_organization(
    session: AsyncSession, user: CurrentUser, request_id: uuid.UUID, reason: str
) -> OrganizationRequest:
    async with session.begin():
        await require_platform(session, user.id, "organizations:verify")
        request = await session.scalar(
            select(OrganizationRequest)
            .where(OrganizationRequest.id == request_id)
            .with_for_update()
        )
        if request is None or request.status != "pending":
            raise HTTPException(409, "Request not pending")
        if request.requester_id == user.id:
            raise HTTPException(403, "Self review forbidden")
        request.status = "rejected"
        request.reviewed_by = user.id
        request.reviewed_at = now_utc()
        audit(
            session,
            user.id,
            "organization.rejected",
            target_id=request.id,
            reason=reason,
        )
    return request


async def register_organization(
    session: AsyncSession, user: CurrentUser, data: OrganizationIn
) -> GoverningOrganization:
    async with session.begin():
        await require_platform(session, user.id, "organizations:verify")
        organization = GoverningOrganization(
            name=data.name,
            evidence_ref=data.evidence_ref,
            organization_type=data.organization_type,
            status="active",
            verified_by=user.id,
            verified_at=now_utc(),
        )
        session.add(organization)
        await session.flush()
        audit(
            session,
            user.id,
            "organization.registered",
            organization_id=organization.id,
            target_id=organization.id,
        )
    return organization


async def grant_authority(
    session: AsyncSession,
    user: CurrentUser,
    organization_id: uuid.UUID,
    data: AuthorityIn,
) -> OrganizationMembership:
    async with session.begin():
        await require_platform(session, user.id, "organizations:verify")
        organization = await session.get(GoverningOrganization, organization_id)
        if organization is None or organization.status != "active":
            raise HTTPException(404, "Organization unavailable")
        if data.user_id == user.id:
            raise HTTPException(403, "Self elevation forbidden")
        if await session.get(Profile, data.user_id) is None:
            raise HTTPException(404, "User must sign in first")
        member = await session.scalar(
            select(OrganizationMembership)
            .where(
                OrganizationMembership.organization_id == organization_id,
                OrganizationMembership.user_id == data.user_id,
            )
            .with_for_update()
        )
        if member is None:
            member = OrganizationMembership(
                organization_id=organization_id, user_id=data.user_id
            )
            session.add(member)
            await session.flush()
        elif member.status != "active":
            # A new verification grants authority, not historic delegations.
            await session.execute(
                delete(OrganizationMembershipRole).where(
                    OrganizationMembershipRole.membership_id == member.id
                )
            )
        member.status = "active"
        member.verified_at = now_utc()
        member.jurisdiction = data.jurisdiction
        member.verified_by = user.id
        member.evidence_ref = data.evidence_ref
        role = await role_by_name(session, "organization", "authority")
        if await session.get(OrganizationMembershipRole, (member.id, role.id)) is None:
            session.add(
                OrganizationMembershipRole(membership_id=member.id, role_id=role.id)
            )
        audit(
            session,
            user.id,
            "authority.verified",
            organization_id=organization_id,
            target_id=member.id,
        )
    return member


async def revoke_authority(
    session: AsyncSession,
    user: CurrentUser,
    organization_id: uuid.UUID,
    membership_id: uuid.UUID,
) -> OrganizationMembership:
    async with session.begin():
        await require_platform(session, user.id, "organizations:verify")
        member = await session.scalar(
            select(OrganizationMembership)
            .where(
                OrganizationMembership.id == membership_id,
                OrganizationMembership.organization_id == organization_id,
            )
            .with_for_update()
        )
        if member is None:
            raise HTTPException(404, "Authority unavailable")
        if member.user_id == user.id:
            raise HTTPException(403, "Self revocation forbidden")
        member.status = "revoked"
        await session.execute(
            update(TerritorialGrant)
            .where(
                TerritorialGrant.membership_id == membership_id,
                TerritorialGrant.revoked_at.is_(None),
            )
            .values(revoked_at=now_utc(), revoked_by=user.id)
        )
        audit(
            session,
            user.id,
            "authority.revoked",
            organization_id=organization_id,
            target_id=membership_id,
        )
    return member
