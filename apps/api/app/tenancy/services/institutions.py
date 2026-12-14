import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.identity_access.auth import CurrentUser
from app.identity_access.models import DirectorAssignment
from app.identity_access.policies import require_organization
from app.tenancy.models import (
    GoverningOrganization,
    Institution,
    InstitutionCircuitAssignment,
)
from app.tenancy.repository import (
    audit,
    circuit_for_organization,
    get_institution_for_update,
)
from app.tenancy.schemas import InstitutionIn
from app.tenancy.territorial_policy import (
    require_central,
    require_institution_authority,
)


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
            existing.province,
            existing.canton,
            existing.district,
            existing.map_coordinates,
            initial_circuit,
        ) != (
            data.name,
            data.institution_type,
            data.official_code,
            data.jurisdiction,
            data.province,
            data.canton,
            data.district,
            data.map_coordinates,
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
