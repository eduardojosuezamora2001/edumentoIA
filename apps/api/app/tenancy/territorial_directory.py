import uuid

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.catalog_policy import CATALOG_PERMISSION
from app.tenancy.models import (
    EducationalCircuit,
    GoverningOrganization,
    RegionalEducationDirectorate,
)
from app.tenancy.territorial_models import TerritorialGrant
from app.tenancy.territorial_policy import (
    MANAGE_TERRITORY,
    academic_directory_grants,
    circuit_directory_access,
    grants_query,
    legacy_organization_access,
    regional_directory_access,
)
from app.tenancy.territorial_schemas import (
    RegionalDetailOut,
    RegionalDirectoryOut,
    TerritoryCapabilities,
    TerritoryUnitOut,
)


def capabilities(user_id: uuid.UUID, organization_id: uuid.UUID):
    return (
        central_permission(user_id, organization_id, "mep:manage_grants").label(
            "grant"
        ),
        central_permission(user_id, organization_id, "mep:assign_circuit").label(
            "assign"
        ),
        central_permission(user_id, organization_id, "mep:review_proposals").label(
            "review"
        ),
        central_permission(user_id, organization_id, "institutions:create").label(
            "create_center"
        ),
        central_permission(
            user_id, organization_id, "institutions:assign_director"
        ).label("director"),
        grants_query(user_id, "mep:propose")
        .where(TerritorialGrant.organization_id == organization_id)
        .exists()
        .label("propose"),
    )


async def regional_directory(
    session: AsyncSession,
    user_id: uuid.UUID,
    organization_id: uuid.UUID,
) -> RegionalDirectoryOut:
    legacy = legacy_organization_access(
        user_id, organization_id, "institutions:read"
    ).exists()
    catalog = legacy_organization_access(
        user_id, organization_id, CATALOG_PERMISSION, whole=True
    ).exists()
    territorial = (
        grants_query(user_id, "institutions:read")
        .where(
            TerritorialGrant.organization_id == organization_id,
        )
        .exists()
    )
    manage = territory_management(user_id, organization_id)
    options = (
        await session.execute(
            select(
                catalog.label("can_manage_catalog"),
                legacy.label("can_view_unassigned"),
                manage.label("can_manage_territory"),
                academic_directory_grants(user_id, organization_id)
                .exists()
                .label("can_read_academic_directory"),
                *capabilities(user_id, organization_id),
            )
            .select_from(GoverningOrganization)
            .where(
                GoverningOrganization.id == organization_id,
                GoverningOrganization.organization_type == "MEP",
                GoverningOrganization.status == "active",
                or_(legacy, territorial, catalog),
            )
        )
    ).one_or_none()
    if options is None:
        raise HTTPException(404, "Regional directory unavailable")

    region = RegionalEducationDirectorate
    items = (
        await session.scalars(
            select(region)
            .where(
                region.organization_id == organization_id,
                regional_directory_access(user_id),
            )
            .order_by(region.name, region.code, region.id)
        )
    ).all()
    return RegionalDirectoryOut(
        items=[TerritoryUnitOut.model_validate(item) for item in items],
        can_manage_catalog=options.can_manage_catalog,
        can_view_unassigned=options.can_view_unassigned,
        can_manage_territory=options.can_manage_territory,
        can_read_academic_directory=options.can_read_academic_directory,
        management=TerritoryCapabilities.model_validate(options._mapping),
    )


async def regional_detail(
    session: AsyncSession,
    user_id: uuid.UUID,
    organization_id: uuid.UUID,
    regional_directorate_id: uuid.UUID,
) -> RegionalDetailOut:
    region = RegionalEducationDirectorate
    circuit = EducationalCircuit
    # Fetch region and authorized circuits together so a revocation cannot disclose rows in between.
    rows = (
        await session.execute(
            select(
                region,
                circuit,
                territory_management(user_id, organization_id).label(
                    "can_manage_territory"
                ),
                *capabilities(user_id, organization_id),
            )
            .outerjoin(
                circuit,
                (
                    (circuit.regional_directorate_id == region.id)
                    & circuit_directory_access(user_id)
                ),
            )
            .where(
                region.id == regional_directorate_id,
                region.organization_id == organization_id,
                regional_directory_access(user_id),
            )
            .order_by(circuit.code, circuit.name, circuit.id)
        )
    ).all()
    if not rows:
        raise HTTPException(404, "Regional directorate unavailable")
    directorate = rows[0][0]
    return RegionalDetailOut(
        id=directorate.id,
        code=directorate.code,
        name=directorate.name,
        circuits=[
            TerritoryUnitOut.model_validate(item)
            for row in rows
            if (item := row[1]) is not None
        ],
        can_manage_territory=rows[0].can_manage_territory,
        management=TerritoryCapabilities.model_validate(rows[0]._mapping),
    )


def territory_management(user_id: uuid.UUID, organization_id: uuid.UUID):
    return central_permission(user_id, organization_id, MANAGE_TERRITORY)


def central_permission(user_id: uuid.UUID, organization_id: uuid.UUID, permission: str):
    return (
        grants_query(user_id, permission)
        .where(
            TerritorialGrant.organization_id == organization_id,
            TerritorialGrant.profile == "mep_central",
        )
        .exists()
    )
