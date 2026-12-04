import asyncio
from pathlib import Path
from urllib.parse import urlparse
from uuid import UUID, uuid4

import pytest
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.database import Base, get_session
from app.identity_access.auth import CurrentUser, current_user
from app.identity_access.models import (
    OrganizationMembership,
    PlatformMembership,
    PlatformMembershipRole,
    Profile,
    Role,
    now_utc,
)
from app.main import create_app
from app.students.models import Student, StudentInstitutionRecord
from app.tenancy.models import (
    EducationalCircuit,
    GoverningOrganization,
    Institution,
    InstitutionCircuitAssignment,
    RegionalEducationDirectorate,
)
from app.tenancy.territorial_models import TerritorialGrant
from app.tenancy.territorial_schemas import CircuitMoveIn
from app.tenancy.territorial_service import assign_circuit


@pytest.fixture
def territorial_database_url():
    settings = get_settings()
    if not settings.database_url or settings.app_env not in ("local", "test"):
        pytest.skip("PostgreSQL test DATABASE_URL required")
    url = make_url(settings.database_url)
    if url.host not in ("localhost", "127.0.0.1", "::1"):
        hostname = urlparse(settings.supabase_url or "").hostname
        assert hostname, "SUPABASE_URL is required to verify the test target"
        project = hostname.split(".")[0]
        assert project in (url.host or "") or project in (url.username or "")
    return url


def test_territorial_permissions_and_proposals_in_postgresql(territorial_database_url):
    asyncio.run(exercise_territory(territorial_database_url))


async def prepare_schema(connection, schema):
    await connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    await connection.execute(
        text(f'SET LOCAL search_path TO "{schema}", extensions, pg_catalog')
    )
    tables = {
        "profiles",
        "roles",
        "role_permissions",
        "platform_memberships",
        "platform_membership_roles",
        "organization_memberships",
        "organization_membership_roles",
        "governing_organizations",
        "institutions",
        "regional_education_directorates",
        "educational_circuits",
        "institution_circuit_assignments",
        "institution_memberships",
        "institution_membership_roles",
        "institution_director_assignments",
        "director_transfer_requests",
        "administrative_audit_events",
        "institution_staff_invitations",
        "students",
        "student_institution_records",
    }
    config = Config()
    config.set_main_option(
        "script_location",
        str(Path(__file__).resolve().parents[1] / "alembic"),
    )
    scripts = ScriptDirectory.from_config(config)

    def upgrade(sync):
        Base.metadata.create_all(
            sync,
            tables=[t for t in Base.metadata.sorted_tables if t.name in tables],
        )
        sync.exec_driver_sql(
            "ALTER TABLE organization_memberships DROP CONSTRAINT uq_org_membership_owner"
        )
        sync.exec_driver_sql(
            "INSERT INTO roles SELECT * FROM public.roles WHERE name NOT IN ('mep_central','mep_regional','mep_circuit')"
        )
        sync.exec_driver_sql(
            "INSERT INTO role_permissions SELECT p.* FROM public.role_permissions p JOIN roles r ON r.id = p.role_id"
        )
        with Operations.context(MigrationContext.configure(sync)):
            for key in ("5e1c8a4d2b73", "2c8e4a1f7b96", "46a7d218f5c3", "1ca956e741be"):
                revision = scripts.get_revision(key)
                assert revision is not None
                revision.module.upgrade()

    await connection.run_sync(upgrade)


async def exercise_territory(url):
    engine = create_async_engine(url, connect_args={"connect_timeout": 8})
    schema = f"test_territory_{uuid4().hex}"
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            try:
                await prepare_schema(connection, schema)
                session_factory = async_sessionmaker(
                    bind=connection,
                    expire_on_commit=False,
                    join_transaction_mode="create_savepoint",
                )
                await exercise_api(session_factory)
            finally:
                await transaction.rollback()
    finally:
        await engine.dispose()


async def exercise_api(session_factory):
    ids = {
        name: uuid4()
        for name in (
            "verifier",
            "central",
            "approver",
            "regional",
            "supervisor",
            "director",
            "successor",
            "legacy",
            "legacy_global",
            "outsider",
        )
    }
    mep, other, north, south = (uuid4() for _ in range(4))
    north_a, north_b, south_a = (uuid4() for _ in range(3))
    async with session_factory.begin() as session:
        session.add_all(
            Profile(id=value, email=f"{key}@example.test") for key, value in ids.items()
        )
        session.add_all(
            [
                GoverningOrganization(
                    id=mep,
                    name="MEP ficticio",
                    evidence_ref="fixture",
                    organization_type="MEP",
                    status="active",
                ),
                GoverningOrganization(
                    id=other,
                    name="Otra organización",
                    evidence_ref="fixture",
                    organization_type="INA",
                    status="active",
                ),
            ]
        )
        role = await session.scalar(
            select(Role).where(Role.scope_type == "platform", Role.name == "verifier")
        )
        membership = PlatformMembership(user_id=ids["verifier"], verified_at=now_utc())
        session.add(membership)
        await session.flush()
        session.add(
            PlatformMembershipRole(membership_id=membership.id, role_id=role.id)
        )
        session.add_all(
            [
                RegionalEducationDirectorate(
                    id=north, organization_id=mep, code="N", name="Norte ficticia"
                ),
                RegionalEducationDirectorate(
                    id=south, organization_id=mep, code="S", name="Sur ficticia"
                ),
            ]
        )
        await session.flush()
        for circuit, region, code in (
            (north_a, north, "A"),
            (north_b, north, "B"),
            (south_a, south, "A"),
        ):
            session.add(
                EducationalCircuit(
                    id=circuit,
                    organization_id=mep,
                    regional_directorate_id=region,
                    code=code,
                    name=f"Circuito {code}",
                )
            )

    app = create_app()
    acting = "verifier"

    async def use_session():
        async with session_factory() as session:
            yield session

    async def use_identity():
        return CurrentUser(ids[acting], f"{acting}@example.test", True)

    app.dependency_overrides.update(
        {get_session: use_session, current_user: use_identity}
    )
    org = f"/api/v1/organizations/{mep}"
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:

        async def action(actor, method, path, expected, **kwargs):
            nonlocal acting
            acting = actor
            response = await client.request(method, path, **kwargs)
            assert response.status_code == expected, (
                actor,
                method,
                path,
                response.text,
            )
            return response.json()

        def grant(user, profile, **scope):
            return {
                "user_id": str(ids[user]),
                "profile": profile,
                "evidence_ref": "Verificación ficticia",
                **scope,
            }

        await action(
            "verifier",
            "POST",
            f"{org}/territorial-grants",
            201,
            json=grant("central", "mep_central"),
        )
        await action(
            "verifier",
            "POST",
            f"{org}/territorial-grants",
            201,
            json=grant("approver", "mep_central"),
        )
        await action(
            "central",
            "POST",
            f"{org}/territorial-grants",
            403,
            json=grant("outsider", "mep_central"),
        )
        await action(
            "central",
            "POST",
            f"{org}/territorial-grants",
            403,
            json=grant("central", "mep_regional", regional_directorate_id=str(north)),
        )
        regional = await action(
            "central",
            "POST",
            f"{org}/territorial-grants",
            201,
            json=grant("regional", "mep_regional", regional_directorate_id=str(north)),
        )
        supervisor = await action(
            "central",
            "POST",
            f"{org}/territorial-grants",
            201,
            json=grant("supervisor", "mep_circuit", circuit_id=str(north_a)),
        )
        await action(
            "central",
            "POST",
            f"{org}/territorial-grants",
            409,
            json=grant("supervisor", "mep_circuit", circuit_id=str(north_a)),
        )
        await action(
            "verifier",
            "POST",
            f"{org}/authorities",
            200,
            json={
                "user_id": str(ids["legacy"]),
                "jurisdiction": "legacy",
                "evidence_ref": "Fixture",
            },
        )

        async def center(name, circuit, actor="central", expected=201):
            return await action(
                actor,
                "POST",
                f"{org}/institutions",
                expected,
                headers={"Idempotency-Key": str(uuid4())},
                json={
                    "name": name,
                    "institution_type": "school",
                    "jurisdiction": "legacy",
                    "circuit_id": str(circuit),
                },
            )

        school = (await center("Escuela ficticia", north_a))["id"]
        college = (await center("Colegio ficticio", north_b))["id"]
        outside = (await center("Centro sur ficticio", south_a))["id"]
        await center("Alta indebida", north_a, "regional", 403)
        await center("Centro no autorizado", north_a, "legacy", 403)

        regional_directory = f"{org}/regional-directorates"
        await action("outsider", "GET", regional_directory, 404)
        await action(
            "central",
            "GET",
            f"/api/v1/organizations/{other}/regional-directorates",
            404,
        )
        central_regions = await action("central", "GET", regional_directory, 200)
        assert {item["id"] for item in central_regions["items"]} == {
            str(north),
            str(south),
        }
        assert not central_regions["can_manage_catalog"]
        assert central_regions["can_manage_territory"]
        assert central_regions["management"] == {
            "grant": True,
            "assign": True,
            "review": True,
            "create_center": True,
            "propose": False,
            "director": True,
        }
        regional_regions = await action("regional", "GET", regional_directory, 200)
        assert [item["id"] for item in regional_regions["items"]] == [str(north)]
        assert not regional_regions["can_manage_territory"]
        assert {
            name for name, allowed in regional_regions["management"].items() if allowed
        } == {"propose"}
        await action("regional", "GET", f"{regional_directory}/{south}", 404)
        regional_circuits = await action(
            "regional", "GET", f"{regional_directory}/{north}", 200
        )
        assert {item["id"] for item in regional_circuits["circuits"]} == {
            str(north_a),
            str(north_b),
        }
        supervisor_circuits = await action(
            "supervisor", "GET", f"{regional_directory}/{north}", 200
        )
        assert [item["id"] for item in supervisor_circuits["circuits"]] == [
            str(north_a)
        ]
        assert not any(supervisor_circuits["management"].values())
        await action("supervisor", "GET", f"{regional_directory}/{south}", 404)
        legacy_regions = await action("legacy", "GET", regional_directory, 200)
        assert legacy_regions["items"] == []
        assert legacy_regions["can_view_unassigned"]

        async def directory(actor, **params):
            return await action(
                actor, "GET", "/api/v1/me/institution-directory", 200, params=params
            )

        first = await directory("regional", limit=1)
        second = await directory("regional", limit=1, cursor=first["next_cursor"])
        assert {first["items"][0]["id"], second["items"][0]["id"]} == {school, college}
        assert [row["id"] for row in (await directory("supervisor"))["items"]] == [
            school
        ]
        assert (await directory("regional", regional_directorate_id=str(south)))[
            "items"
        ] == []
        assert (await directory("supervisor", circuit_id=str(north_b)))["items"] == []
        assert (await directory("legacy"))["items"] == []
        assert (await directory("outsider"))["items"] == []

        await action(
            "verifier",
            "POST",
            f"{org}/authorities",
            200,
            json={"user_id": str(ids["legacy_global"]), "evidence_ref": "Fixture"},
        )
        global_legacy_regions = await action(
            "legacy_global", "GET", regional_directory, 200
        )
        assert (
            len(global_legacy_regions["items"]) == 2
            and global_legacy_regions["can_manage_catalog"]
        )
        for actor, allowed in (
            ("legacy_global", True),
            ("regional", False),
            ("legacy", False),
        ):
            context = await action(actor, "GET", "/api/v1/me/context", 200)
            assert (
                next(
                    item for item in context["organizations"] if item["id"] == str(mep)
                )["can_manage_catalog"]
                is allowed
            )
        unassigned = await action(
            "legacy_global",
            "POST",
            f"{org}/institutions",
            201,
            headers={"Idempotency-Key": str(uuid4())},
            json={"name": "Centro sin circuito", "institution_type": "school"},
        )
        assert [
            item["id"]
            for item in await action(
                "legacy_global",
                "GET",
                f"{org}/institutions",
                200,
                params={"unassigned": "true"},
            )
        ] == [unassigned["id"]]
        assert [
            item["id"]
            for item in await action(
                "central",
                "GET",
                f"{org}/institutions",
                200,
                params={"unassigned": "true"},
            )
        ] == [unassigned["id"]]
        assert {
            row["id"]
            for row in await action("regional", "GET", f"{org}/institutions", 200)
        } == {school, college}
        await action("regional", "GET", f"/api/v1/institutions/{outside}", 403)
        await action("supervisor", "GET", f"/api/v1/institutions/{school}", 200)
        assert (
            await action("central", "GET", f"/api/v1/institutions/{school}/staff", 200)
            == []
        )
        await action("regional", "GET", f"/api/v1/institutions/{school}/staff", 403)
        await action(
            "central",
            "POST",
            f"{org}/academic-catalog",
            403,
            json={"code": "TEST", "name": "Curso ficticio", "kind": "subject"},
        )

        proposals = f"{org}/territorial-proposals"
        reason = {"reason": "Solicitud ficticia"}
        request = {
            "kind": "director",
            "institution_id": school,
            "candidate_user_id": str(ids["director"]),
            **reason,
        }
        await action(
            "regional",
            "POST",
            f"/api/v1/institutions/{school}/director-transfers",
            403,
            json={"candidate_user_id": str(ids["director"]), **reason},
        )
        await action("supervisor", "POST", proposals, 403, json=request)
        await action(
            "regional",
            "POST",
            proposals,
            403,
            json={**request, "institution_id": outside},
        )
        submitted = await action("regional", "POST", proposals, 201, json=request)
        review = {"decision": "approve", **reason}
        review_path = f"{proposals}/{submitted['id']}/review"
        await action("regional", "POST", review_path, 403, json=review)
        resolved = await action("central", "POST", review_path, 200, json=review)
        await action("central", "POST", review_path, 409, json=review)
        transfer = f"/api/v1/director-transfers/{resolved['result_id']}"
        queue = "/api/v1/me/director-transfers"
        assert (await action("director", "GET", queue, 200))[0]["action"] == "accept"
        assert await action("supervisor", "GET", queue, 200) == []
        await action("director", "POST", f"{transfer}/accept", 200)
        assert (await action("central", "GET", queue, 200))[0]["action"] is None
        assert (await action("approver", "GET", queue, 200))[0]["action"] == "approve"
        await action("central", "POST", f"{transfer}/approve", 403)
        await action("approver", "POST", f"{transfer}/approve", 200)
        assert (await action("central", "GET", queue, 200))[0]["action"] == "execute"
        await action("central", "POST", f"{transfer}/execute", 200)
        async with session_factory.begin() as session:
            south_center = await session.get(Institution, UUID(outside))
            assert south_center is not None
            south_center.status = "active"
            for institution, name in [
                (school, "Prueba Norte"),
                (outside, "Prueba Sur"),
            ]:
                student = Student(id=uuid4())
                session.add(student)
                await session.flush()
                session.add(
                    StudentInstitutionRecord(
                        institution_id=UUID(institution),
                        student_id=student.id,
                        display_name=name,
                    )
                )
        oversight = f"{org}/academic-oversight"
        central_students = await action(
            "central", "GET", f"{oversight}/students", 200, params={"search": "Prueba"}
        )
        assert {item["name"] for item in central_students} == {
            "Prueba Norte",
            "Prueba Sur",
        }
        regional_students = await action(
            "regional", "GET", f"{oversight}/students", 200, params={"search": "Prueba"}
        )
        assert [item["name"] for item in regional_students] == ["Prueba Norte"]
        assert set(regional_students[0]) == {"id", "name", "center"}
        await action(
            "regional", "GET", f"{oversight}/centers/{outside}/classrooms", 404
        )
        await action("regional", "GET", f"{oversight}/centers/{outside}/schedule", 404)
        await action("director", "GET", f"{oversight}/centers", 403)
        await action("supervisor", "GET", f"{oversight}/centers", 403)
        async with session_factory.begin() as session:
            south_center = await session.get(Institution, UUID(outside))
            assert south_center is not None
            south_center.status = "pending_setup"
        assert await action("director", "GET", queue, 200) == []
        details = await action(
            "supervisor", "GET", f"/api/v1/institutions/{school}", 200
        )
        assert details["director_user_id"] == str(ids["director"])
        center_path = f"/api/v1/institutions/{school}"
        capabilities = await action(
            "central", "GET", f"{center_path}/staff-capabilities", 200
        )
        assert capabilities["invite_roles"] == ["administrator"]
        await action(
            "central",
            "POST",
            f"{center_path}/staff-invitations",
            403,
            json={"email": "outsider@example.test", "role_name": "teacher"},
        )
        admin_invitation = await action(
            "central",
            "POST",
            f"{center_path}/staff-invitations",
            201,
            json={"email": "outsider@example.test", "role_name": "administrator"},
        )
        admin_member = await action(
            "outsider",
            "POST",
            "/api/v1/staff-invitations/accept",
            200,
            json={"token": admin_invitation["token"]},
        )
        listed = await action("central", "GET", f"{center_path}/staff", 200)
        admin_row = next(row for row in listed if row["id"] == admin_member["id"])
        director_row = next(row for row in listed if row["roles"] == ["director"])
        assert admin_row["can_suspend"] and not director_row["can_suspend"]
        await action(
            "central",
            "PATCH",
            f"{center_path}/staff/{director_row['id']}",
            409,
            json={"status": "suspended"},
        )
        admin_url = f"{center_path}/staff/{admin_member['id']}"
        await action("regional", "PATCH", admin_url, 403, json={"status": "suspended"})
        await action("central", "PATCH", admin_url, 200, json={"status": "suspended"})
        await action("central", "PATCH", admin_url, 200, json={"status": "active"})
        await action("central", "POST", f"{admin_url}/revoke", 200)
        assert details["organization_name"] == "MEP ficticio"
        assert details["regional_directorate_id"] == str(north)
        assert details["circuit_id"] == str(north_a) and details["can_browse_region"]
        assert not (
            await action("director", "GET", f"/api/v1/institutions/{school}", 200)
        )["can_browse_region"]
        await action("director", "GET", f"/api/v1/institutions/{school}/staff", 200)
        await action(
            "central",
            "POST",
            f"/api/v1/institutions/{school}/suspend",
            200,
            json=reason,
        )
        assert [
            row["id"]
            for row in (await directory("supervisor", status="suspended"))["items"]
        ] == [school]
        await action("supervisor", "GET", f"/api/v1/institutions/{school}", 200)
        await action(
            "approver",
            "POST",
            f"/api/v1/institutions/{school}/reactivate",
            200,
            json=reason,
        )

        registration = await action(
            "regional",
            "POST",
            proposals,
            201,
            json={
                "kind": "register",
                "institution": {
                    "name": "Centro propuesto",
                    "institution_type": "school",
                    "circuit_id": str(north_a),
                },
                **reason,
            },
        )
        assert (
            await action(
                "central",
                "POST",
                f"{proposals}/{registration['id']}/review",
                200,
                json=review,
            )
        )["status"] == "approved"
        second_grant = await action(
            "central",
            "POST",
            f"{org}/territorial-grants",
            201,
            json=grant("regional", "mep_regional", regional_directorate_id=str(south)),
        )
        await action("regional", "GET", f"/api/v1/institutions/{outside}", 200)
        await action(
            "regional",
            "POST",
            proposals,
            403,
            json={
                "kind": "assign",
                "institution_id": school,
                "circuit_id": str(south_a),
                **reason,
            },
        )
        await action(
            "central",
            "POST",
            f"{org}/territorial-grants/{second_grant['id']}/revoke",
            200,
            json=reason,
        )
        proposed_move = await action(
            "regional",
            "POST",
            proposals,
            201,
            json={
                "kind": "assign",
                "institution_id": school,
                "circuit_id": str(north_b),
                **reason,
            },
        )
        move_path = f"{org}/institutions/{school}/circuit-assignment"
        await action(
            "regional",
            "POST",
            move_path,
            403,
            json={"circuit_id": str(north_b), **reason},
        )
        await action(
            "central",
            "POST",
            f"{proposals}/{proposed_move['id']}/review",
            200,
            json=review,
        )
        await action("supervisor", "GET", f"/api/v1/institutions/{school}", 403)
        stale = await action(
            "regional",
            "POST",
            proposals,
            201,
            json={**request, "candidate_user_id": str(ids["successor"])},
        )
        await action(
            "central",
            "POST",
            move_path,
            200,
            json={"circuit_id": str(south_a), **reason},
        )
        await action(
            "central", "POST", f"{proposals}/{stale['id']}/review", 409, json=review
        )
        await action("regional", "GET", f"/api/v1/institutions/{school}", 403)
        await action("director", "GET", f"/api/v1/institutions/{school}/staff", 200)
        await action(
            "central",
            "POST",
            f"{org}/territorial-grants/{regional['id']}/revoke",
            200,
            json=reason,
        )
        await action(
            "central",
            "POST",
            f"{org}/territorial-grants/{supervisor['id']}/revoke",
            200,
            json=reason,
        )
        assert (await directory("regional"))["items"] == []
        assert (await directory("supervisor"))["items"] == []

        region_payload = {"code": "demo-extra", "name": "Regional adicional ficticia"}
        await action(
            "legacy_global", "POST", regional_directory, 403, json=region_payload
        )
        await action(
            "central",
            "POST",
            f"/api/v1/organizations/{other}/regional-directorates",
            403,
            json=region_payload,
        )
        created_region = await action(
            "central", "POST", regional_directory, 201, json=region_payload
        )
        assert created_region["code"] == "DEMO-EXTRA"
        await action("central", "POST", regional_directory, 409, json=region_payload)
        circuits_path = f"{regional_directory}/{created_region['id']}/circuits"
        circuit_payload = {"code": "01", "name": "Circuito adicional ficticio"}
        await action("legacy_global", "POST", circuits_path, 403, json=circuit_payload)
        created_circuit = await action(
            "central", "POST", circuits_path, 201, json=circuit_payload
        )
        await action("central", "POST", circuits_path, 409, json=circuit_payload)
        assert (
            await action(
                "central", "GET", f"{regional_directory}/{created_region['id']}", 200
            )
        )["circuits"] == [created_circuit]

    async with session_factory() as session:
        history = (
            await session.scalars(
                select(InstitutionCircuitAssignment)
                .where(
                    InstitutionCircuitAssignment.institution_id == UUID(school),
                )
                .order_by(InstitutionCircuitAssignment.starts_at)
            )
        ).all()
        assert [row.circuit_id for row in history] == [north_a, north_b, south_a]
        assert history[0].ends_at == history[1].starts_at
        assert history[1].ends_at == history[2].starts_at
        assert history[2].ends_at is None


def test_concurrent_mep_circuit_moves_preserve_history(territorial_database_url):
    asyncio.run(exercise_concurrent_moves(territorial_database_url))


async def exercise_concurrent_moves(url):
    engine = create_async_engine(url, connect_args={"connect_timeout": 8})
    schema = f"test_territory_race_{uuid4().hex}"
    organization, region, institution, actor = (uuid4() for _ in range(4))
    circuits = [uuid4() for _ in range(3)]
    search_path = text(f'SET LOCAL search_path TO "{schema}", extensions, pg_catalog')
    try:
        async with engine.begin() as connection:
            await prepare_schema(connection, schema)
            factory = async_sessionmaker(
                bind=connection, join_transaction_mode="create_savepoint"
            )
            async with factory.begin() as session:
                session.add_all(
                    [
                        Profile(id=actor, email="central-concurrencia@example.test"),
                        GoverningOrganization(
                            id=organization,
                            name="MEP ficticio",
                            evidence_ref="fixture",
                            organization_type="MEP",
                            status="active",
                        ),
                    ]
                )
                await session.flush()
                member = OrganizationMembership(
                    organization_id=organization, user_id=actor, verified_at=now_utc()
                )
                session.add_all(
                    [
                        member,
                        RegionalEducationDirectorate(
                            id=region,
                            organization_id=organization,
                            code="DRE-F",
                            name="Regional ficticia",
                        ),
                        Institution(
                            id=institution,
                            governing_organization_id=organization,
                            name="Colegio ficticio",
                            institution_type="college",
                            creation_key=uuid4(),
                            created_by=actor,
                        ),
                    ]
                )
                await session.flush()
                session.add(
                    TerritorialGrant(
                        organization_id=organization,
                        membership_id=member.id,
                        profile="mep_central",
                        granted_by=actor,
                        evidence_ref="fixture",
                    )
                )
                session.add_all(
                    EducationalCircuit(
                        id=circuit,
                        organization_id=organization,
                        regional_directorate_id=region,
                        code=str(index),
                        name=f"Circuito ficticio {index}",
                    )
                    for index, circuit in enumerate(circuits)
                )
                await session.flush()
                session.add(
                    InstitutionCircuitAssignment(
                        institution_id=institution,
                        organization_id=organization,
                        circuit_id=circuits[0],
                        starts_at=now_utc(),
                    )
                )

        barrier = asyncio.Barrier(2)

        async def move(circuit_id):
            async with engine.begin() as connection:
                await connection.execute(search_path)
                factory = async_sessionmaker(
                    bind=connection, join_transaction_mode="create_savepoint"
                )
                async with factory() as session:
                    await barrier.wait()
                    return await assign_circuit(
                        session,
                        CurrentUser(actor, None, True),
                        organization,
                        institution,
                        CircuitMoveIn(
                            circuit_id=circuit_id, reason="Prueba concurrente"
                        ),
                    )

        async with asyncio.timeout(30), asyncio.TaskGroup() as tasks:
            tasks.create_task(move(circuits[1]))
            tasks.create_task(move(circuits[2]))

        async with engine.begin() as connection:
            await connection.execute(search_path)
            factory = async_sessionmaker(bind=connection)
            async with factory() as session:
                history = (
                    await session.scalars(
                        select(InstitutionCircuitAssignment)
                        .where(
                            InstitutionCircuitAssignment.institution_id == institution,
                        )
                        .order_by(InstitutionCircuitAssignment.starts_at)
                    )
                ).all()
                assert history[0].circuit_id == circuits[0]
                assert {row.circuit_id for row in history[1:]} == set(circuits[1:])
                assert history[0].ends_at == history[1].starts_at
                assert history[1].ends_at == history[2].starts_at
                assert history[2].ends_at is None
    finally:
        try:
            async with engine.begin() as connection:
                # The identifier is generated for this test, never provided by configuration.
                await connection.execute(
                    text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
                )
        finally:
            await engine.dispose()
