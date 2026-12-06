import uuid
from datetime import timedelta
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.identity_access.auth import CurrentUser
from app.identity_access.models import (
    DirectorAssignment,
    InstitutionMembership,
    InstitutionMembershipRole,
    Profile,
    now_utc,
)
from app.tenancy.models import DirectorTransfer
from app.tenancy.repository import (
    audit,
    get_institution_for_update,
    institution_membership,
    pending_director_transfers,
    role_by_name,
)
from app.tenancy.schemas import DirectorIn, DirectorQueueItem
from app.tenancy.services.staff_eligibility import (
    is_expired,
    require_single_administrative_center,
)
from app.tenancy.territorial_policy import require_institution_authority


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
