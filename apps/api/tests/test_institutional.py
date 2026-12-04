import uuid
from contextlib import ExitStack
from datetime import UTC, datetime
from urllib.parse import urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.database import get_session
from app.identity_access.auth import CurrentUser, current_user
from app.identity_access.models import (
    PlatformMembership,
    PlatformMembershipRole,
    Profile,
    Role,
)
from app.main import app


def test_institutional_isolation_and_director_continuity():
    settings = get_settings()
    if not settings.database_url:
        pytest.skip("Set DATABASE_URL for Supabase PostgreSQL integration tests")
    database_url = make_url(settings.database_url)
    if database_url.host not in ("localhost", "127.0.0.1", "::1"):
        project_ref = urlparse(settings.supabase_url or "").hostname
        if not project_ref:
            pytest.fail("SUPABASE_URL is required to verify the integration target")
        project_ref = project_ref.split(".")[0]
        if project_ref not in (database_url.host or "") and project_ref not in (
            database_url.username or ""
        ):
            pytest.fail("DATABASE_URL must target the configured Supabase project")
    engine = create_async_engine(settings.database_url)
    holder = {}

    async def setup():
        connection = await engine.connect()
        holder["connection"] = connection
        holder["transaction"] = await connection.begin()
        factory = async_sessionmaker(
            bind=connection,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        holder["factory"] = factory
        async with factory.begin() as session:
            verifier_role = await session.scalar(
                select(Role).where(
                    Role.scope_type == "platform", Role.name == "verifier"
                )
            )
            assert verifier_role is not None, "Apply Alembic migration before tests"
            verifier = Profile(id=users["verifier"], email="verifier@example.test")
            session.add(verifier)
            await session.flush()
            member = PlatformMembership(
                user_id=verifier.id,
                status="active",
                verified_at=datetime.now(UTC),
            )
            session.add(member)
            await session.flush()
            session.add(
                PlatformMembershipRole(
                    membership_id=member.id, role_id=verifier_role.id
                )
            )

    async def teardown():
        try:
            await holder["transaction"].rollback()
        finally:
            await holder["connection"].close()
            await engine.dispose()

    users = {
        name: uuid.uuid4()
        for name in (
            "verifier",
            "mep",
            "mep_approver",
            "ina",
            "ina_approver",
            "director",
            "next_director",
            "staff",
        )
    }
    actor = {"name": "verifier"}
    email_verified = {"value": True}

    async def session_override():
        async with holder["factory"]() as session:
            yield session

    def user_override():
        name = actor["name"]
        return CurrentUser(users[name], f"{name}@example.test", email_verified["value"])

    app.dependency_overrides[get_session] = session_override
    app.dependency_overrides[current_user] = user_override
    stack = ExitStack()
    client = stack.enter_context(TestClient(app))

    def as_user(name):
        actor["name"] = name

    try:
        client.portal.call(setup)
        for name in users:
            as_user(name)
            assert client.post("/api/v1/profiles/me").status_code == 200

        as_user("staff")
        assert client.get("/api/v1/admin/organizations").status_code == 403
        assert (
            client.post(
                "/api/v1/admin/profiles/lookup", json={"email": "mep@example.test"}
            ).status_code
            == 403
        )
        rejected_request = client.post(
            "/api/v1/organization-requests",
            json={
                "proposed_name": "Solicitud incompleta",
                "organization_type": "PRIVATE",
                "evidence_ref": "reference-to-external-evidence",
            },
        )
        assert rejected_request.status_code == 201
        assert client.get("/api/v1/organization-requests").status_code == 403
        assert client.get("/api/v1/me/platform-capabilities").json() == {
            "can_verify_organizations": False
        }
        as_user("verifier")
        assert client.get("/api/v1/me/platform-capabilities").json() == {
            "can_verify_organizations": True
        }
        assert len(client.get("/api/v1/organization-requests").json()) == 1
        request_id = rejected_request.json()["id"]
        rejected = client.post(
            f"/api/v1/organization-requests/{request_id}/reject",
            json={"reason": "Evidence requires clarification"},
        )
        assert rejected.status_code == 200 and rejected.json()["status"] == "rejected"
        assert (
            client.post(
                f"/api/v1/organization-requests/{request_id}/approve"
            ).status_code
            == 409
        )
        as_user("staff")
        independent_request = client.post(
            "/api/v1/organization-requests",
            json={
                "proposed_name": "Centro independiente",
                "organization_type": "PRIVATE",
                "evidence_ref": "verified-external-record",
            },
        )
        as_user("verifier")
        independent = client.post(
            f"/api/v1/organization-requests/{independent_request.json()['id']}/approve"
        )
        assert independent.status_code == 200
        assert client.get("/api/v1/organization-requests").json() == []
        independent_id = independent.json()["id"]
        as_user("staff")
        assert client.get("/api/v1/me/context").json() == {
            "organizations": [],
            "institutions": [],
        }
        assert (
            client.post(
                f"/api/v1/organizations/{independent_id}/institutions",
                json={"name": "Sin autoridad", "institution_type": "school"},
                headers={"Idempotency-Key": str(uuid.uuid4())},
            ).status_code
            == 403
        )

        as_user("verifier")
        mep = client.post(
            "/api/v1/organizations",
            json={
                "name": "MEP piloto",
                "organization_type": "MEP",
                "evidence_ref": "mep-verified-evidence",
            },
        ).json()["id"]
        ina = client.post(
            "/api/v1/organizations",
            json={
                "name": "INA piloto",
                "organization_type": "INA",
                "evidence_ref": "ina-verified-evidence",
            },
        ).json()["id"]
        listed = client.get("/api/v1/admin/organizations")
        assert listed.status_code == 200
        assert {item["id"] for item in listed.json()} >= {mep, ina, independent_id}
        profile_lookup = client.post(
            "/api/v1/admin/profiles/lookup", json={"email": "MEP@example.test"}
        )
        assert profile_lookup.status_code == 200
        assert profile_lookup.json()["id"] == str(users["mep"])
        for organization_id, name, jurisdiction in (
            (mep, "mep", "north"),
            (mep, "mep_approver", "north"),
            (ina, "ina", None),
            (ina, "ina_approver", None),
        ):
            result = client.post(
                f"/api/v1/organizations/{organization_id}/authorities",
                json={
                    "user_id": str(users[name]),
                    "jurisdiction": jurisdiction,
                    "evidence_ref": "verified-pilot-record",
                },
            )
            assert result.status_code == 200, result.text

        as_user("mep")
        context = client.get("/api/v1/me/context")
        assert context.status_code == 200
        assert {item["id"] for item in context.json()["organizations"]} == {mep}
        assert context.json()["institutions"] == []
        path = f"/api/v1/organizations/{mep}/institutions"
        assert (
            client.post(
                path,
                json={"name": "Missing key", "institution_type": "school"},
            ).status_code
            == 422
        )
        assert (
            client.post(
                f"/api/v1/organizations/{ina}/institutions",
                json={"name": "Forbidden", "institution_type": "school"},
                headers={"Idempotency-Key": str(uuid.uuid4())},
            ).status_code
            == 403
        )
        assert (
            client.post(
                path,
                json={
                    "name": "Outside",
                    "institution_type": "school",
                    "jurisdiction": "south",
                },
                headers={"Idempotency-Key": str(uuid.uuid4())},
            ).status_code
            == 403
        )
        assert (
            client.post(
                path,
                json={"name": "Unscoped", "institution_type": "school"},
                headers={"Idempotency-Key": str(uuid.uuid4())},
            ).status_code
            == 403
        )
        creation_key = str(uuid.uuid4())
        created = client.post(
            path,
            json={
                "name": "School North",
                "institution_type": "school",
                "jurisdiction": "north",
            },
            headers={"Idempotency-Key": creation_key},
        )
        assert created.status_code == 201, created.text
        institution_id = created.json()["id"]
        detail = client.get(f"/api/v1/institutions/{institution_id}")
        assert detail.status_code == 200
        assert detail.json()["name"] == "School North"
        assert detail.json()["director_user_id"] is None
        as_user("ina")
        assert client.get(f"/api/v1/institutions/{institution_id}").status_code == 403
        as_user("mep")
        replay = client.post(
            path,
            json={
                "name": "School North",
                "institution_type": "school",
                "jurisdiction": "north",
            },
            headers={"Idempotency-Key": creation_key},
        )
        assert replay.status_code == 201 and replay.json()["id"] == institution_id
        assert (
            client.post(
                path,
                json={
                    "name": "Different",
                    "institution_type": "school",
                    "jurisdiction": "north",
                },
                headers={"Idempotency-Key": creation_key},
            ).status_code
            == 409
        )
        assert (
            client.get(f"/api/v1/organizations/{ina}/institutions").status_code == 403
        )

        transfer = client.post(
            f"/api/v1/institutions/{institution_id}/director-transfers",
            json={
                "candidate_user_id": str(users["director"]),
                "reason": "Initial appointment",
            },
        )
        assert transfer.status_code == 201, transfer.text
        transfer_id = transfer.json()["id"]
        as_user("director")
        email_verified["value"] = False
        assert (
            client.post(f"/api/v1/director-transfers/{transfer_id}/accept").status_code
            == 403
        )
        email_verified["value"] = True
        assert (
            client.post(f"/api/v1/director-transfers/{transfer_id}/accept").status_code
            == 200
        )
        as_user("mep")
        assert (
            client.post(f"/api/v1/director-transfers/{transfer_id}/approve").status_code
            == 403
        )
        as_user("mep_approver")
        assert (
            client.post(f"/api/v1/director-transfers/{transfer_id}/approve").status_code
            == 200
        )
        as_user("mep")
        executed = client.post(f"/api/v1/director-transfers/{transfer_id}/execute")
        assert executed.status_code == 200, executed.text
        suspended = client.post(
            f"/api/v1/institutions/{institution_id}/suspend",
            json={"reason": "Pilot pause"},
        )
        assert suspended.status_code == 200
        as_user("director")
        assert (
            client.get(f"/api/v1/institutions/{institution_id}/staff").status_code
            == 404
        )
        assert (
            client.post(
                f"/api/v1/organizations/{mep}/authorities",
                json={"user_id": str(users["staff"]), "evidence_ref": "forbidden"},
            ).status_code
            == 403
        )
        as_user("mep")
        assert (
            client.post(
                f"/api/v1/institutions/{institution_id}/reactivate",
                json={"reason": "Pilot resumed"},
            ).status_code
            == 200
        )

        as_user("ina")
        ina_institution = client.post(
            f"/api/v1/organizations/{ina}/institutions",
            json={"name": "INA Center", "institution_type": "institute"},
            headers={"Idempotency-Key": str(uuid.uuid4())},
        )
        assert ina_institution.status_code == 201
        ina_institution_id = ina_institution.json()["id"]
        ina_transfer = client.post(
            f"/api/v1/institutions/{ina_institution_id}/director-transfers",
            json={
                "candidate_user_id": str(users["director"]),
                "reason": "Second directorship",
            },
        ).json()["id"]
        as_user("director")
        assert (
            client.post(f"/api/v1/director-transfers/{ina_transfer}/accept").status_code
            == 200
        )
        as_user("ina_approver")
        assert (
            client.post(
                f"/api/v1/director-transfers/{ina_transfer}/approve"
            ).status_code
            == 200
        )
        as_user("ina")
        assert (
            client.post(
                f"/api/v1/director-transfers/{ina_transfer}/execute"
            ).status_code
            == 409
        )

        as_user("director")
        staff_path = f"/api/v1/institutions/{institution_id}/staff"
        assert (
            client.post(
                f"/api/v1/institutions/{institution_id}/staff-invitations",
                json={
                    "email": "staff@example.test",
                    "role_name": "director",
                },
            ).status_code
            == 422
        )
        director_membership_id = next(
            item["id"]
            for item in client.get(staff_path).json()
            if item["user_id"] == str(users["director"])
        )
        assert (
            client.post(
                f"/api/v1/institutions/{ina_institution_id}/staff/{director_membership_id}/revoke"
            ).status_code
            == 403
        )
        assert (
            client.post(f"{staff_path}/{director_membership_id}/revoke").status_code
            == 409
        )
        assert (
            client.get(f"/api/v1/institutions/{ina_institution_id}/staff").status_code
            == 403
        )
        invitation = client.post(
            f"/api/v1/institutions/{institution_id}/staff-invitations",
            json={"email": "staff@example.test", "role_name": "administrator"},
        )
        assert invitation.status_code == 201, invitation.text
        token = invitation.json()["token"]
        as_user("next_director")
        assert (
            client.post(
                "/api/v1/staff-invitations/accept", json={"token": token}
            ).status_code
            == 403
        )
        as_user("staff")
        accepted = client.post(
            "/api/v1/staff-invitations/accept", json={"token": token}
        )
        assert accepted.status_code == 200, accepted.text
        assert (
            client.post(
                "/api/v1/staff-invitations/accept", json={"token": token}
            ).status_code
            == 404
        )
        staff_membership_id = accepted.json()["id"]
        as_user("director")
        invited_self = client.post(
            f"/api/v1/institutions/{institution_id}/staff-invitations",
            json={"email": "director@example.test", "role_name": "administrator"},
        )
        assert invited_self.status_code == 403
        teacher_invitation = client.post(
            f"/api/v1/institutions/{institution_id}/staff-invitations",
            json={"email": "staff@example.test", "role_name": "teacher"},
        )
        assert teacher_invitation.status_code == 201
        as_user("staff")
        second_role = client.post(
            "/api/v1/staff-invitations/accept",
            json={"token": teacher_invitation.json()["token"]},
        )
        assert second_role.status_code == 200
        assert second_role.json()["id"] == staff_membership_id
        assert client.get(staff_path).status_code == 200
        as_user("director")
        pending_invitation = client.post(
            f"/api/v1/institutions/{institution_id}/staff-invitations",
            json={"email": "staff@example.test", "role_name": "teacher"},
        )
        assert pending_invitation.status_code == 201
        assert (
            client.patch(
                f"{staff_path}/{staff_membership_id}", json={"status": "suspended"}
            ).status_code
            == 200
        )
        as_user("staff")
        assert client.get(staff_path).status_code == 403
        assert (
            client.post(
                "/api/v1/staff-invitations/accept",
                json={"token": pending_invitation.json()["token"]},
            ).status_code
            == 409
        )
        as_user("director")
        assert (
            client.patch(
                f"{staff_path}/{staff_membership_id}", json={"status": "active"}
            ).status_code
            == 200
        )
        as_user("staff")
        assert client.get(staff_path).status_code == 200
        as_user("director")
        assert (
            client.post(f"{staff_path}/{staff_membership_id}/revoke").status_code == 200
        )
        assert (
            client.post(f"{staff_path}/{staff_membership_id}/revoke").status_code == 200
        )

        as_user("staff")
        assert client.get(staff_path).status_code == 403
        as_user("mep")
        second = client.post(
            f"/api/v1/institutions/{institution_id}/director-transfers",
            json={
                "candidate_user_id": str(users["next_director"]),
                "reason": "Succession",
            },
        ).json()["id"]
        as_user("next_director")
        assert (
            client.post(f"/api/v1/director-transfers/{second}/accept").status_code
            == 200
        )
        as_user("mep_approver")
        assert (
            client.post(f"/api/v1/director-transfers/{second}/approve").status_code
            == 200
        )
        as_user("mep")
        assert (
            client.post(
                f"/api/v1/institutions/{institution_id}/suspend",
                json={"reason": "Pause before succession"},
            ).status_code
            == 200
        )
        assert (
            client.post(f"/api/v1/director-transfers/{second}/execute").status_code
            == 409
        )
        assert (
            client.post(
                f"/api/v1/institutions/{institution_id}/reactivate",
                json={"reason": "Resume after review"},
            ).status_code
            == 200
        )
        assert (
            client.post(f"/api/v1/director-transfers/{second}/execute").status_code
            == 200
        )
        as_user("director")
        assert client.get(staff_path).status_code == 403
        assert (
            client.get(f"/api/v1/institutions/{ina_institution_id}/staff").status_code
            == 403
        )
        as_user("next_director")
        assert client.get(staff_path).status_code == 200
        assert (
            client.get(f"/api/v1/institutions/{ina_institution_id}/staff").status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/institutions/{ina_institution_id}/staff-invitations",
                json={"email": "staff@example.test", "role_name": "administrator"},
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/v1/institutions/{ina_institution_id}/audit-events"
            ).status_code
            == 403
        )
        as_user("verifier")
        authority_membership = client.post(
            f"/api/v1/organizations/{mep}/authorities",
            json={
                "user_id": str(users["mep"]),
                "jurisdiction": "north",
                "evidence_ref": "verified-pilot-record",
            },
        ).json()["id"]
        assert (
            client.post(
                f"/api/v1/organizations/{mep}/authorities/{authority_membership}/revoke"
            ).status_code
            == 200
        )
        as_user("mep")
        assert (
            client.get(f"/api/v1/organizations/{mep}/institutions").status_code == 403
        )
    finally:
        app.dependency_overrides.clear()
        if "transaction" in holder:
            client.portal.call(teardown)
        stack.close()
