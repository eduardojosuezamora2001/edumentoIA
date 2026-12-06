import uuid
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    Profile,
    Role,
    now_utc,
)
from app.tenancy.staff_access import ADMIN_ROLES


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
