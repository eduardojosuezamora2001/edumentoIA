import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal, get_args

from fastapi import HTTPException
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.identity_access.auth import CurrentUser
from app.identity_access.models import (
    DirectorAssignment,
    InstitutionMembership,
    InstitutionMembershipRole,
    OrganizationMembership,
    OrganizationMembershipRole,
    Profile,
    Role,
    now_utc,
)
from app.identity_access.policies import (
    require_organization,
    require_platform,
)
from app.tenancy.models import (
    DirectorTransfer,
    GoverningOrganization,
    Institution,
    InstitutionCircuitAssignment,
    OrganizationRequest,
    StaffInvitation,
)
from app.tenancy.repository import (
    audit,
    circuit_for_organization,
    ensure_profile,
    get_institution_for_update,
    institution_membership,
    pending_director_transfers,
    role_by_name,
)
from app.tenancy.schemas import (
    AuthorityIn,
    DelegableStaffRole,
    DirectorIn,
    DirectorQueueItem,
    InstitutionIn,
    OrganizationIn,
    OrganizationRequestIn,
    StaffInvitationIn,
)
from app.tenancy.staff_access import (
    ADMIN_ROLES,
    member_roles,
    require_staff_change,
    staff_access,
)
from app.tenancy.territorial_models import TerritorialGrant
from app.tenancy.territorial_policy import (
    require_central,
    require_institution_authority,
)


def is_expired(expires_at: datetime) -> bool:
    value = expires_at if expires_at.tzinfo else expires_at.replace(tzinfo=UTC)
    return value < now_utc()


async def require_single_administrative_center(
    session: AsyncSession, user_id: uuid.UUID, institution_id: uuid.UUID
) -> None:
    # Serialize appointments, invitations and reactivations for the same person.
    await session.scalar(
        select(Profile.id).where(Profile.id == user_id).with_for_update()
    )
    other = await session.scalar(
        select(InstitutionMembership.id)
        .join(
            InstitutionMembershipRole,
            InstitutionMembershipRole.membership_id == InstitutionMembership.id,
        )
        .join(Role, Role.id == InstitutionMembershipRole.role_id)
        .where(
            InstitutionMembership.user_id == user_id,
            InstitutionMembership.institution_id != institution_id,
            InstitutionMembership.status == "active",
            Role.scope_type == "institution",
            Role.name.in_(ADMIN_ROLES),
        )
        .limit(1)
    )
    if other is not None:
        raise HTTPException(
            409, "An administrative role is already active at another institution"
        )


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


async def create_institution(
    session: AsyncSession,
    user: CurrentUser,
    organization_id: uuid.UUID,
    data: InstitutionIn,
    creation_key: uuid.UUID,
) -> Institution:
    async with session.begin():
        return await create_institution_in_transaction(
            session, user, organization_id, data, creation_key
        )


async def create_institution_in_transaction(
    session: AsyncSession,
    user: CurrentUser,
    organization_id: uuid.UUID,
    data: InstitutionIn,
    creation_key: uuid.UUID,
) -> Institution:
    organization = await session.get(GoverningOrganization, organization_id)
    if organization is None or organization.status != "active":
        raise HTTPException(404, "Organization unavailable")
    if data.circuit_id is None:
        await require_organization(
            session, user.id, organization_id, "institutions:create", data.jurisdiction
        )
    else:
        await require_central(session, user.id, organization_id, "institutions:create")
        if (
            await circuit_for_organization(session, organization_id, data.circuit_id)
            is None
        ):
            raise HTTPException(404, "Circuit unavailable")
    existing = await session.scalar(
        select(Institution).where(
            Institution.governing_organization_id == organization_id,
            Institution.creation_key == creation_key,
        )
    )
    if existing:
        await require_institution_authority(
            session, user.id, existing.id, "institutions:create"
        )
        initial_circuit = await session.scalar(
            select(InstitutionCircuitAssignment.circuit_id).where(
                InstitutionCircuitAssignment.institution_id == existing.id,
                InstitutionCircuitAssignment.starts_at == existing.created_at,
            )
        )
        if (
            existing.name,
            existing.institution_type,
            existing.official_code,
            existing.jurisdiction,
            initial_circuit,
        ) != (
            data.name,
            data.institution_type,
            data.official_code,
            data.jurisdiction,
            data.circuit_id,
        ):
            raise HTTPException(
                409, "Idempotency key reused with different institution"
            )
        return existing
    institution = Institution(
        governing_organization_id=organization_id,
        created_by=user.id,
        creation_key=creation_key,
        **data.model_dump(exclude={"circuit_id"}),
    )
    session.add(institution)
    await session.flush()
    if data.circuit_id is not None:
        session.add(
            InstitutionCircuitAssignment(
                institution_id=institution.id,
                organization_id=organization_id,
                circuit_id=data.circuit_id,
                starts_at=institution.created_at,
            )
        )
        audit(
            session,
            user.id,
            "territory.assigned_on_registration",
            organization_id=organization_id,
            institution_id=institution.id,
            target_id=data.circuit_id,
        )
    audit(
        session,
        user.id,
        "institution.created",
        organization_id=organization_id,
        institution_id=institution.id,
        target_id=institution.id,
    )
    return institution


async def request_director(
    session: AsyncSession,
    user: CurrentUser,
    institution_id: uuid.UUID,
    data: DirectorIn,
) -> DirectorTransfer:
    async with session.begin():
        return await request_director_in_transaction(
            session, user, institution_id, data
        )


async def request_director_in_transaction(
    session: AsyncSession,
    user: CurrentUser,
    institution_id: uuid.UUID,
    data: DirectorIn,
) -> DirectorTransfer:
    institution = await get_institution_for_update(session, institution_id)
    if institution is None or institution.status not in ("pending_setup", "active"):
        raise HTTPException(404, "Institution unavailable")
    await require_institution_authority(
        session,
        user.id,
        institution.id,
        "institutions:assign_director",
    )
    if data.candidate_user_id == user.id:
        raise HTTPException(403, "Self appointment forbidden")
    if await session.get(Profile, data.candidate_user_id) is None:
        raise HTTPException(404, "Candidate must sign in before appointment")
    pending = await session.scalar(
        select(DirectorTransfer.id).where(
            DirectorTransfer.institution_id == institution_id,
            DirectorTransfer.status.in_(
                ["awaiting_acceptance", "awaiting_approval", "approved"]
            ),
            DirectorTransfer.expires_at > now_utc(),
        )
    )
    if pending:
        raise HTTPException(409, "Director transfer already pending")
    transfer = DirectorTransfer(
        institution_id=institution_id,
        candidate_user_id=data.candidate_user_id,
        requested_by=user.id,
        reason=data.reason,
        expires_at=now_utc() + timedelta(days=7),
    )
    session.add(transfer)
    await session.flush()
    audit(
        session,
        user.id,
        "director.requested",
        institution_id=institution_id,
        target_id=transfer.id,
    )
    return transfer


async def director_queue(
    session: AsyncSession, user: CurrentUser
) -> list[DirectorQueueItem]:
    verified = bool(user.email and user.email_verified)
    rows = await pending_director_transfers(
        session, user.id, verified_candidate=verified
    )
    results = []
    for item, name, can_assign in rows:
        action: Literal["accept", "approve", "execute"] | None = None
        if (
            item.status == "awaiting_acceptance"
            and item.candidate_user_id == user.id
            and verified
        ):
            action = "accept"
        elif (
            item.status == "awaiting_approval"
            and can_assign
            and user.id not in (item.requested_by, item.candidate_user_id)
        ):
            action = "approve"
        elif item.status == "approved" and can_assign:
            action = "execute"
        results.append(
            DirectorQueueItem(
                id=item.id,
                institution_id=item.institution_id,
                institution_name=name,
                candidate_user_id=item.candidate_user_id,
                status=item.status,
                reason=item.reason,
                action=action,
            )
        )
    return results


async def accept_director(
    session: AsyncSession, user: CurrentUser, transfer_id: uuid.UUID
) -> DirectorTransfer:
    async with session.begin():
        if not user.email or not user.email_verified:
            raise HTTPException(403, "Verified email required")
        transfer = await session.scalar(
            select(DirectorTransfer)
            .where(DirectorTransfer.id == transfer_id)
            .with_for_update()
        )
        if transfer is None or transfer.candidate_user_id != user.id:
            raise HTTPException(404, "Transfer unavailable")
        if transfer.status != "awaiting_acceptance" or is_expired(transfer.expires_at):
            raise HTTPException(409, "Transfer unavailable")
        transfer.status = "awaiting_approval"
        transfer.accepted_at = now_utc()
        audit(
            session,
            user.id,
            "director.accepted",
            institution_id=transfer.institution_id,
            target_id=transfer.id,
        )
    return transfer


async def approve_director(
    session: AsyncSession, user: CurrentUser, transfer_id: uuid.UUID
) -> DirectorTransfer:
    async with session.begin():
        transfer = await session.scalar(
            select(DirectorTransfer)
            .where(DirectorTransfer.id == transfer_id)
            .with_for_update()
        )
        if transfer is None:
            raise HTTPException(404, "Transfer unavailable")
        institution = await get_institution_for_update(session, transfer.institution_id)
        if institution is None or institution.status not in ("active", "pending_setup"):
            raise HTTPException(409, "Institution unavailable for director transfer")
        await require_institution_authority(
            session,
            user.id,
            institution.id,
            "institutions:assign_director",
        )
        if transfer.status != "awaiting_approval" or is_expired(transfer.expires_at):
            raise HTTPException(409, "Transfer unavailable")
        if user.id in (transfer.requested_by, transfer.candidate_user_id):
            raise HTTPException(403, "Independent approver required")
        transfer.status = "approved"
        transfer.approved_by = user.id
        transfer.approved_at = now_utc()
        audit(
            session,
            user.id,
            "director.approved",
            institution_id=transfer.institution_id,
            target_id=transfer.id,
        )
    return transfer


async def execute_director(
    session: AsyncSession, user: CurrentUser, transfer_id: uuid.UUID
) -> DirectorTransfer:
    async with session.begin():
        transfer = await session.scalar(
            select(DirectorTransfer)
            .where(DirectorTransfer.id == transfer_id)
            .with_for_update()
        )
        if transfer is None:
            raise HTTPException(404, "Transfer unavailable")
        institution = await get_institution_for_update(session, transfer.institution_id)
        if institution is None:
            raise HTTPException(404, "Institution unavailable")
        await require_institution_authority(
            session,
            user.id,
            institution.id,
            "institutions:assign_director",
        )
        if transfer.status == "executed":
            return transfer
        if institution.status not in ("active", "pending_setup"):
            raise HTTPException(409, "Institution unavailable for director transfer")
        if transfer.status != "approved" or is_expired(transfer.expires_at):
            raise HTTPException(409, "Transfer unavailable")
        if transfer.approved_by is None:
            raise HTTPException(409, "Transfer has no independent approval")
        for authority in {transfer.requested_by, transfer.approved_by} - {user.id}:
            await require_institution_authority(
                session,
                authority,
                institution.id,
                "institutions:assign_director",
            )
        member = await institution_membership(
            session, institution.id, transfer.candidate_user_id, lock=True
        )
        if member is not None and member.status == "suspended":
            raise HTTPException(409, "Candidate membership is suspended")
        await require_single_administrative_center(
            session, transfer.candidate_user_id, institution.id
        )
        prior = await session.scalar(
            select(DirectorAssignment)
            .where(
                DirectorAssignment.institution_id == institution.id,
                DirectorAssignment.ends_at.is_(None),
            )
            .with_for_update()
        )
        if prior:
            prior.ends_at = now_utc()
            previous_member = await session.get(
                InstitutionMembership, prior.membership_id
            )
            if previous_member:
                director_role = await role_by_name(session, "institution", "director")
                await session.execute(
                    delete(InstitutionMembershipRole).where(
                        InstitutionMembershipRole.membership_id == previous_member.id,
                        InstitutionMembershipRole.role_id == director_role.id,
                    )
                )
                remaining_role = await session.scalar(
                    select(InstitutionMembershipRole.role_id).where(
                        InstitutionMembershipRole.membership_id == previous_member.id
                    )
                )
                if remaining_role is None:
                    previous_member.status = "revoked"
        if member is None:
            member = InstitutionMembership(
                institution_id=institution.id, user_id=transfer.candidate_user_id
            )
            session.add(member)
            await session.flush()
        elif member.status == "revoked":
            await session.execute(
                delete(InstitutionMembershipRole).where(
                    InstitutionMembershipRole.membership_id == member.id
                )
            )
        member.status = "active"
        director_role = await role_by_name(session, "institution", "director")
        existing_role = await session.get(
            InstitutionMembershipRole, (member.id, director_role.id)
        )
        if existing_role is None:
            session.add(
                InstitutionMembershipRole(
                    membership_id=member.id,
                    role_id=director_role.id,
                    granted_by=user.id,
                )
            )
        session.add(
            DirectorAssignment(
                institution_id=institution.id,
                membership_id=member.id,
                appointed_by=user.id,
            )
        )
        if institution.status == "pending_setup":
            institution.status = "active"
        transfer.status = "executed"
        transfer.executed_at = now_utc()
        audit(
            session,
            user.id,
            "director.executed",
            organization_id=institution.governing_organization_id,
            institution_id=institution.id,
            target_id=transfer.id,
        )
    return transfer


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


async def transition_institution(
    session: AsyncSession,
    user: CurrentUser,
    institution_id: uuid.UUID,
    new_status: str,
    reason: str,
) -> Institution:
    transitions = {
        "pending_setup": set(),
        "active": {"suspended", "archived"},
        "suspended": {"active", "archived"},
        "archived": set(),
    }
    async with session.begin():
        institution = await get_institution_for_update(session, institution_id)
        if institution is None:
            raise HTTPException(404, "Institution unavailable")
        permission = (
            "institutions:archive"
            if new_status == "archived"
            else "institutions:suspend"
        )
        await require_institution_authority(
            session,
            user.id,
            institution.id,
            permission,
        )
        if new_status not in transitions[institution.status]:
            raise HTTPException(409, "Invalid institution transition")
        if new_status == "active" and not await session.scalar(
            select(DirectorAssignment.id).where(
                DirectorAssignment.institution_id == institution_id,
                DirectorAssignment.ends_at.is_(None),
            )
        ):
            raise HTTPException(409, "Active director required")
        institution.status = new_status
        audit(
            session,
            user.id,
            f"institution.{new_status}",
            organization_id=institution.governing_organization_id,
            institution_id=institution_id,
            target_id=institution_id,
            reason=reason,
        )
    return institution
