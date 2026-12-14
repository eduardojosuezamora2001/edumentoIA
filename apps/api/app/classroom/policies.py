import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.models import Group, Offering, Period, TeachingAssignment
from app.classroom.models import Participant
from app.classroom.repository import scoped
from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    Role,
    RolePermission,
)
from app.students.repository import active_enrollment
from app.tenancy.models import Institution


async def group_access(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    group: uuid.UUID,
    *,
    write=False,
) -> bool:
    tenant = await session.get(Institution, institution)
    resource = await scoped(session, Group, institution, group)
    if tenant is None or tenant.status != "active" or resource is None:
        raise HTTPException(404, "Classroom unavailable")
    if resource.status == "closed":
        period_status = await session.scalar(
            select(Period.status)
            .join(Offering, Offering.period_id == Period.id)
            .where(
                Offering.id == resource.offering_id,
                Offering.institution_id == institution,
                Period.institution_id == institution,
            )
        )
        if period_status == "closed":
            raise HTTPException(404, "Classroom unavailable")
    membership = await session.scalar(
        select(InstitutionMembership).where(
            InstitutionMembership.user_id == actor,
            InstitutionMembership.institution_id == institution,
            InstitutionMembership.status == "active",
        )
    )
    if membership is None:
        raise HTTPException(403, "Active membership required")
    assigned = await session.scalar(
        select(TeachingAssignment.id).where(
            TeachingAssignment.group_id == group,
            TeachingAssignment.institution_id == institution,
            TeachingAssignment.membership_id == membership.id,
            TeachingAssignment.status == "active",
        )
    )
    teacher_permission = await session.scalar(
        select(RolePermission.permission)
        .join(Role, Role.id == RolePermission.role_id)
        .join(InstitutionMembershipRole, InstitutionMembershipRole.role_id == Role.id)
        .where(
            InstitutionMembershipRole.membership_id == membership.id,
            Role.scope_type == "institution",
            RolePermission.permission == "classroom:teach",
        )
    )
    teacher = assigned is not None and teacher_permission is not None
    if write and (not teacher or resource.status == "closed"):
        raise HTTPException(403, "Active teaching assignment required")
    if not teacher:
        participant = await session.scalar(
            select(Participant.id).where(
                Participant.group_id == group,
                Participant.institution_id == institution,
                Participant.membership_id == membership.id,
                Participant.status == "active",
            )
        )
        if participant is None:
            raise HTTPException(403, "Classroom access required")
        if not await active_enrollment(session, institution, actor, group):
            raise HTTPException(403, "Active enrollment required")
    return teacher
