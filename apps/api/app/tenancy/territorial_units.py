import uuid

from fastapi import HTTPException
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.tenancy import repository
from app.tenancy.models import EducationalCircuit, RegionalEducationDirectorate
from app.tenancy.territorial_policy import MANAGE_TERRITORY, require_central
from app.tenancy.territorial_schemas import TerritoryUnitIn


async def create_region(
    session: AsyncSession,
    actor: uuid.UUID,
    organization_id: uuid.UUID,
    data: TerritoryUnitIn,
) -> RegionalEducationDirectorate:
    async with session.begin():
        await require_central(session, actor, organization_id, MANAGE_TERRITORY)
        region = await session.scalar(
            insert(RegionalEducationDirectorate)
            .values(
                organization_id=organization_id,
                name=data.name,
                code=data.code.upper(),
                source_ref=data.source_ref,
            )
            .on_conflict_do_nothing(constraint="uq_regional_directorate_code")
            .returning(RegionalEducationDirectorate)
        )
        if region is None:
            raise HTTPException(409, "Regional directorate code already exists")
        repository.audit(
            session,
            actor,
            "territory.region_created",
            organization_id=organization_id,
            target_id=region.id,
            reason=data.source_ref,
        )
    return region


async def create_circuit(
    session: AsyncSession,
    actor: uuid.UUID,
    organization_id: uuid.UUID,
    region_id: uuid.UUID,
    data: TerritoryUnitIn,
) -> EducationalCircuit:
    async with session.begin():
        await require_central(session, actor, organization_id, MANAGE_TERRITORY)
        region = await session.get(RegionalEducationDirectorate, region_id)
        if region is None or region.organization_id != organization_id:
            raise HTTPException(404, "Regional directorate unavailable")
        circuit = await session.scalar(
            insert(EducationalCircuit)
            .values(
                organization_id=organization_id,
                regional_directorate_id=region.id,
                name=data.name,
                code=data.code.upper(),
                source_ref=data.source_ref,
            )
            .on_conflict_do_nothing(constraint="uq_educational_circuit_code")
            .returning(EducationalCircuit)
        )
        if circuit is None:
            raise HTTPException(
                409, "Circuit code already exists within the regional directorate"
            )
        repository.audit(
            session,
            actor,
            "territory.circuit_created",
            organization_id=organization_id,
            target_id=circuit.id,
            reason=data.source_ref,
        )
    return circuit
