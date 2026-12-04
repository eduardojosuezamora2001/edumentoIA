"""Prepare the synthetic MEP geography in eduMentor. Writes require --apply."""

import argparse
import asyncio
import json
import uuid
from urllib.parse import urlparse

from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.academic.catalog_policy import CATALOG_PERMISSION
from app.academic.catalog_service import REGULATION_PERMISSION
from app.core.config import get_settings
from app.identity_access.auth import CurrentUser
from app.identity_access.models import (
    DirectorAssignment,
    InstitutionMembership,
    InstitutionMembershipRole,
    Profile,
)
from app.identity_access.policies import require_organization, require_platform
from app.tenancy import repository, service, territorial_service, territorial_units
from app.tenancy.models import (
    EducationalCircuit,
    GoverningOrganization,
    RegionalEducationDirectorate,
)
from app.tenancy.schemas import InstitutionIn
from app.tenancy.territorial_models import TerritorialGrant
from app.tenancy.territorial_policy import MANAGE_TERRITORY, grants_query
from app.tenancy.territorial_schemas import CircuitMoveIn, GrantIn, TerritoryUnitIn
from scripts.territorial_demo_names import CENTERS, center_name, staff_aliases

PROJECT = "zxpendmigmdjethanlwe"
ORG = uuid.UUID("41bdeb3f-df0c-4b17-a16f-78ad1a81df34")
PILOT_CENTERS = (
    uuid.UUID("fc873e9b-1694-f3f5-a074-6176d1556782"),
    uuid.UUID("3c728604-99ca-880b-105c-fbfa6ecdbeb0"),
)
REGIONS = (
    ("CENTRAL", "Central"),
    ("NORTE", "Norte"),
    ("SUR", "Sur"),
    ("CARIBE", "Caribe"),
    ("PACIFICO", "Pacífico"),
)
SOURCE = "DEMO: piloto territorial ficticio de EduMentor 2026"


async def profile_id(session: AsyncSession, alias: str) -> uuid.UUID:
    email = f"{alias}@edumentor.example.test"
    value = (
        await session.execute(select(Profile.id).where(Profile.email == email))
    ).scalar_one_or_none()
    if value is None:
        raise RuntimeError(f"Existing demo profile required: {email}")
    return value


async def add_team(
    session: AsyncSession,
    center_id: uuid.UUID,
    director_id: uuid.UUID,
    admin_id: uuid.UUID,
    teacher_id: uuid.UUID | None,
    actor_id: uuid.UUID,
) -> None:
    center = await repository.get_institution_for_update(session, center_id)
    if (
        center is None
        or center.governing_organization_id != ORG
        or not center.name.startswith("DEMO 2026 ")
    ):
        raise RuntimeError(
            "Refusing to assign a team outside the designated pilot centers"
        )
    if center.status not in ("pending_setup", "active"):
        raise RuntimeError("Refusing to activate a suspended or archived center")
    director_membership = None
    for name, user_id in (
        ("director", director_id),
        ("administrator", admin_id),
        ("teacher", teacher_id),
    ):
        if user_id is None:
            continue
        member = await repository.institution_membership(
            session, center_id, user_id, lock=True
        )
        if member is None:
            member = InstitutionMembership(
                institution_id=center_id, user_id=user_id, status="active"
            )
            session.add(member)
            await session.flush()
        elif member.status != "active":
            raise RuntimeError("Refusing to reactivate an existing inactive membership")
        if name in ("director", "administrator"):
            await service.require_single_administrative_center(
                session, user_id, center_id
            )
        role = await repository.role_by_name(session, "institution", name)
        if await session.get(InstitutionMembershipRole, (member.id, role.id)) is None:
            session.add(
                InstitutionMembershipRole(
                    membership_id=member.id, role_id=role.id, granted_by=actor_id
                )
            )
            repository.audit(
                session,
                actor_id,
                "demo.team_role_granted",
                organization_id=ORG,
                institution_id=center_id,
                target_id=member.id,
                reason=f"{SOURCE}: {name}",
            )
        if name == "director":
            director_membership = member.id
    assert director_membership is not None
    current = await session.scalar(
        select(DirectorAssignment).where(
            DirectorAssignment.institution_id == center_id,
            DirectorAssignment.ends_at.is_(None),
        )
    )
    if current is None:
        session.add(
            DirectorAssignment(
                institution_id=center_id,
                membership_id=director_membership,
                appointed_by=actor_id,
            )
        )
        repository.audit(
            session,
            actor_id,
            "demo.director_assigned",
            organization_id=ORG,
            institution_id=center_id,
            target_id=director_membership,
            reason=SOURCE,
        )
    elif current.membership_id != director_membership:
        raise RuntimeError("Refusing to replace an existing director")
    if center.status == "pending_setup":
        center.status = "active"
        repository.audit(
            session,
            actor_id,
            "demo.institution_activated",
            organization_id=ORG,
            institution_id=center_id,
            target_id=center_id,
            reason=SOURCE,
        )


async def seed(factory, verifier: uuid.UUID) -> list[dict]:
    async with factory() as session:
        await require_platform(session, verifier, "organizations:verify")
        organization = await session.get(GoverningOrganization, ORG)
        if (
            organization is None
            or organization.organization_type != "MEP"
            or organization.status != "active"
        ):
            raise RuntimeError("Designated pilot MEP organization unavailable")
        central_id = await profile_id(session, "authority-a")
        teams = [
            await profile_id(session, "teacher"),
            await profile_id(session, "teacher-b"),
        ]
        central = await session.scalar(
            grants_query(central_id, MANAGE_TERRITORY).where(
                TerritorialGrant.organization_id == ORG,
                TerritorialGrant.profile == "mep_central",
            )
        )
        for permission in (CATALOG_PERMISSION, REGULATION_PERMISSION):
            await require_organization(
                session, central_id, ORG, permission, jurisdiction=None
            )
    if central is None:
        async with factory() as session:
            await territorial_service.grant_territory(
                session,
                CurrentUser(verifier, None, True),
                ORG,
                GrantIn(
                    user_id=central_id,
                    profile="mep_central",
                    evidence_ref=SOURCE,
                ),
            )

    actor = CurrentUser(central_id, None, True)
    report = []
    for index, (suffix, name) in enumerate(REGIONS):
        region_data = TerritoryUnitIn(
            code=f"DEMO-{suffix}",
            name=f"DEMO DRE {CENTERS[suffix][0]}",
            source_ref=SOURCE,
        )
        async with factory() as session:
            region = await session.scalar(
                select(RegionalEducationDirectorate).where(
                    RegionalEducationDirectorate.organization_id == ORG,
                    RegionalEducationDirectorate.code == region_data.code,
                )
            )
        if region is None:
            async with factory() as session:
                region = await territorial_units.create_region(
                    session, actor.id, ORG, region_data
                )
        if region.name != region_data.name or region.source_ref != SOURCE:
            raise RuntimeError("Demo regional code belongs to different data")
        region_report = {"id": str(region.id), "name": region.name, "circuits": []}
        for slot in range(2):
            code = f"DEMO-{slot + 1:02}"
            circuit_data = TerritoryUnitIn(
                code=code, name=f"DEMO Circuito {name} {slot + 1:02}", source_ref=SOURCE
            )
            async with factory() as session:
                circuit = await session.scalar(
                    select(EducationalCircuit).where(
                        EducationalCircuit.regional_directorate_id == region.id,
                        EducationalCircuit.code == code,
                    )
                )
            if circuit is None:
                async with factory() as session:
                    circuit = await territorial_units.create_circuit(
                        session, actor.id, ORG, region.id, circuit_data
                    )
            if circuit.source_ref != SOURCE or circuit.name != circuit_data.name:
                raise RuntimeError("Demo circuit code belongs to different data")
            async with factory.begin() as session:
                if index == 0:
                    center_id = PILOT_CENTERS[slot]
                    center = await territorial_service.scoped_institution_for_update(
                        session, ORG, center_id
                    )
                    assignment = await repository.current_circuit_assignment(
                        session, center_id
                    )
                    if assignment is not None and assignment.circuit_id != circuit.id:
                        raise RuntimeError(
                            "Refusing to replace an existing circuit assignment"
                        )
                    if assignment is None:
                        await territorial_service.move_circuit_in_transaction(
                            session,
                            actor.id,
                            center,
                            CircuitMoveIn(circuit_id=circuit.id, reason=SOURCE),
                        )
                else:
                    center = await service.create_institution_in_transaction(
                        session,
                        actor,
                        ORG,
                        InstitutionIn(
                            name=center_name(suffix, slot == 1),
                            institution_type="school" if slot == 1 else "college",
                            circuit_id=circuit.id,
                        ),
                        uuid.uuid5(ORG, f"demo-territory-2026-{suffix}-{slot}"),
                    )
                    center_id = center.id
                director_alias, admin_alias = staff_aliases(suffix, slot == 1)
                await add_team(
                    session,
                    center_id,
                    await profile_id(session, director_alias),
                    await profile_id(session, admin_alias),
                    teams[slot],
                    actor.id,
                )
                await session.flush()
                current = await repository.current_circuit_assignment(
                    session, center_id
                )
                if current is None or current.circuit_id != circuit.id:
                    raise RuntimeError("Unexpected demo circuit assignment")
                region_report["circuits"].append(
                    {
                        "name": circuit.name,
                        "center_name": center.name,
                        "center_id": str(center.id),
                    }
                )
        report.append(region_report)
    return report


async def run(verifier: uuid.UUID, apply: bool) -> None:
    settings = get_settings()
    if (
        not settings.database_url
        or not settings.supabase_url
        or settings.app_env not in ("local", "test")
    ):
        raise RuntimeError("eduMentor test configuration required")
    url = make_url(settings.database_url)
    host = urlparse(settings.supabase_url).hostname or ""
    if host.split(".")[0] != PROJECT or (
        PROJECT not in (url.host or "") and PROJECT not in (url.username or "")
    ):
        raise RuntimeError(
            "Connection does not target the authorized eduMentor project"
        )
    engine = create_async_engine(url, connect_args={"connect_timeout": 8})
    try:
        async with engine.connect() as connection:
            async with connection.begin() as transaction:
                await connection.execute(
                    text("SELECT pg_advisory_xact_lock(20261126, 4)")
                )
                factory = async_sessionmaker(
                    bind=connection,
                    expire_on_commit=False,
                    join_transaction_mode="create_savepoint",
                )
                report = await seed(factory, verifier)
                if not apply:
                    await transaction.rollback()
            print(
                json.dumps(
                    {"applied": apply, "regions": report}, ensure_ascii=True, indent=2
                )
            )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-project-ref", required=True, choices=[PROJECT])
    parser.add_argument("--verifier-id", required=True, type=uuid.UUID)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    asyncio.run(run(args.verifier_id, args.apply))
