import uuid
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.models import TeachingAssignment
from app.identity_access.auth import CurrentUser
from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    Role,
)
from app.tenancy.models import GoverningOrganization, Institution, MepTeacherOnboarding
from app.tenancy.repository import audit, institution_membership, role_by_name
from app.tenancy.schemas import DirectorIn, EntityOut
from app.tenancy.services.directors import request_director_in_transaction
from app.tenancy.services.staff_eligibility import require_single_administrative_center
from app.tenancy.staff_access import CENTRAL_ADMIN_PERMISSION, member_roles
from app.tenancy.territorial_policy import require_central


class StaffMobilityIn(BaseModel):
    source_id: uuid.UUID
    destination_id: uuid.UUID
    role: Literal["teacher", "administrator", "director"]
    mode: Literal["assign", "move"]
    reason: str = Field(min_length=5, max_length=1000, pattern=r"\S")


async def change_assignment(
    session: AsyncSession,
    actor: CurrentUser,
    organization_id: uuid.UUID,
    profile_id: uuid.UUID,
    data: StaffMobilityIn,
) -> EntityOut:
    if profile_id == actor.id or data.source_id == data.destination_id:
        raise HTTPException(422, "Invalid assignment")
    async with session.begin():
        organization = await session.get(GoverningOrganization, organization_id)
        if (
            organization is None
            or organization.organization_type != "MEP"
            or organization.status != "active"
        ):
            raise HTTPException(404, "MEP organization unavailable")
        await require_central(
            session, actor.id, organization_id, CENTRAL_ADMIN_PERMISSION
        )
        centers = list(
            await session.scalars(
                select(Institution.id)
                .where(
                    Institution.id.in_((data.source_id, data.destination_id)),
                    Institution.governing_organization_id == organization_id,
                    Institution.status == "active",
                )
                .order_by(Institution.id)
                .with_for_update()
            )
        )
        if len(centers) != 2:
            raise HTTPException(404, "Institution unavailable")
        source = await institution_membership(
            session, data.source_id, profile_id, lock=True
        )
        if source is None or source.status != "active":
            raise HTTPException(404, "Active staff membership unavailable")
        roles = await member_roles(session, source.id)
        if data.role not in roles:
            raise HTTPException(404, "Staff role unavailable")
        if data.role == "director":
            transfer = await request_director_in_transaction(
                session,
                actor,
                data.destination_id,
                DirectorIn(candidate_user_id=profile_id, reason=data.reason),
            )
            return EntityOut(id=transfer.id, status=transfer.status)

        destination = await institution_membership(
            session, data.destination_id, profile_id, lock=True
        )
        if destination is not None and destination.status != "active":
            raise HTTPException(409, "Destination membership is inactive")
        role = await role_by_name(session, "institution", data.role)
        if data.mode == "move":
            if data.role == "administrator":
                remaining = await session.scalar(
                    select(InstitutionMembership.id)
                    .join(InstitutionMembershipRole)
                    .join(Role)
                    .where(
                        InstitutionMembership.institution_id == data.source_id,
                        InstitutionMembership.id != source.id,
                        InstitutionMembership.status == "active",
                        Role.scope_type == "institution",
                        Role.name.in_(("administrator", "director")),
                    )
                    .limit(1)
                )
                if remaining is None and "director" not in roles:
                    raise HTTPException(
                        409, "Origin requires another active administrator or director"
                    )
            if roles == {data.role}:
                source.status = "revoked"
            else:
                grant = await session.get(
                    InstitutionMembershipRole, (source.id, role.id)
                )
                if grant is not None:
                    await session.delete(grant)
            if data.role == "teacher":
                await session.execute(
                    update(TeachingAssignment)
                    .where(
                        TeachingAssignment.membership_id == source.id,
                        TeachingAssignment.status == "active",
                    )
                    .values(status="ended")
                )
                await session.execute(
                    update(MepTeacherOnboarding)
                    .where(
                        MepTeacherOnboarding.organization_id == organization_id,
                        MepTeacherOnboarding.user_id == profile_id,
                        MepTeacherOnboarding.intended_role == "teacher",
                        MepTeacherOnboarding.institution_id == data.source_id,
                    )
                    .values(
                        institution_id=data.destination_id,
                        institution_assigned_by=actor.id,
                    )
                )
            await session.flush()
        if data.role == "administrator":
            await require_single_administrative_center(
                session, profile_id, data.destination_id
            )
        if destination is None:
            destination = InstitutionMembership(
                institution_id=data.destination_id, user_id=profile_id, status="active"
            )
            session.add(destination)
            await session.flush()
        if (
            await session.get(InstitutionMembershipRole, (destination.id, role.id))
            is None
        ):
            session.add(
                InstitutionMembershipRole(
                    membership_id=destination.id,
                    role_id=role.id,
                    granted_by=actor.id,
                )
            )
        audit(
            session,
            actor.id,
            f"staff.{data.role}.{data.mode}",
            organization_id=organization_id,
            institution_id=data.destination_id,
            target_id=profile_id,
            reason=f"Origin: {data.source_id}. {data.reason}",
        )
        return EntityOut(id=destination.id, status=destination.status)
