from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.database import get_session
from app.identity_access.auth import CurrentUser, current_user
from app.identity_access.models import now_utc
from app.main import app
from app.students import institution_transfers as transfers
from app.students.schemas import TransferRequestIn


def test_transfer_post_accepts_browser_json(monkeypatch):
    actor_id, source_id, record_id, destination_id, guardian_id = (
        uuid4() for _ in range(5)
    )
    session = object()
    monkeypatch.setitem(app.dependency_overrides, get_session, lambda: session)
    monkeypatch.setitem(
        app.dependency_overrides, current_user, lambda: CurrentUser(actor_id, None)
    )
    center = {
        "id": str(destination_id),
        "name": "Liceo",
        "institution_type": "college",
        "official_code": None,
        "jurisdiction": None,
        "map_coordinates": None,
    }
    now = now_utc()
    request = AsyncMock(
        return_value={
            "id": str(uuid4()),
            "student_name": "Sofía",
            "source": {**center, "id": str(source_id)},
            "destination": center,
            "section": None,
            "status": "requested",
            "created_at": now,
            "expires_at": now + timedelta(days=30),
            "decided_at": None,
            "decision_note": None,
            "expired": False,
            "completed_at": None,
        }
    )
    monkeypatch.setattr(transfers, "request_transfer", request)
    with TestClient(app) as client:
        response = client.post(
            f"/api/v1/institutions/{source_id}/student-transfers",
            json={
                "record_id": str(record_id),
                "destination_id": str(destination_id),
                "guardian_link_id": str(guardian_id),
                "evidence_ref": "ACTA1",
                "evidence_verified": True,
                "guardian_phone": "80000000",
            },
            headers={"X-EduMentor-Request": "1", "X-EduMentor-User": str(actor_id)},
        )
    assert response.status_code == 201, response.json()
    data = request.await_args.args[3]
    assert (data.record_id, data.destination_id, data.guardian_link_id) == (
        record_id,
        destination_id,
        guardian_id,
    )


def test_request_requires_explicit_verification():
    with pytest.raises(ValidationError, match="evidence_verified"):
        TransferRequestIn.model_validate(
            {
                "destination_id": uuid4(),
                "record_id": uuid4(),
                "guardian_link_id": uuid4(),
                "evidence_ref": "Authorized case A1",
                "evidence_verified": False,
            }
        )


@pytest.mark.anyio
async def test_revoked_guardian_cannot_approve_or_open_a_transfer_record(monkeypatch):
    transfer = SimpleNamespace(
        source_id=uuid4(),
        source_record_id=uuid4(),
        guardian_link_id=uuid4(),
    )
    link = SimpleNamespace(record_id=transfer.source_record_id, status="revoked")
    lookup = AsyncMock(return_value=link)
    monkeypatch.setattr(transfers.repository, "guardian_link", lookup)
    session = MagicMock()
    session.get = AsyncMock(return_value=SimpleNamespace(status="active"))
    with pytest.raises(HTTPException) as error:
        await transfers.verified_link(session, transfer, lock=True)
    assert error.value.status_code == 403
    assert lookup.await_args.kwargs["lock"]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("status", "decision_is_current", "expected"),
    [
        ("completed", True, None),
        ("requested", True, 409),
        ("awaiting_guardian_confirmation", False, 409),
    ],
)
async def test_confirmation_checks_current_decision_before_enrollment(
    monkeypatch, status, decision_is_current, expected
):
    actor = uuid4()
    decided_at = now_utc()
    transfer = SimpleNamespace(
        source_id=uuid4(),
        destination_id=uuid4(),
        source_record_id=uuid4(),
        status=status,
        expires_at=decided_at + timedelta(days=1),
        decided_at=decided_at,
    )
    session = MagicMock()
    monkeypatch.setattr(transfers.service, "require_guardian_access", AsyncMock())
    monkeypatch.setattr(transfers, "find_transfer", AsyncMock(return_value=transfer))
    monkeypatch.setattr(transfers, "lock_configuration", AsyncMock())
    monkeypatch.setattr(transfers.repository, "record", AsyncMock())
    monkeypatch.setattr(
        transfers,
        "verified_link",
        AsyncMock(return_value=SimpleNamespace(guardian_user_id=actor)),
    )
    monkeypatch.setattr(transfers, "view", AsyncMock(return_value="completed"))
    plan = AsyncMock()
    monkeypatch.setattr(transfers, "enrollment_plan", plan)
    request_time = (
        decided_at if decision_is_current else decided_at - timedelta(seconds=1)
    )
    if expected:
        with pytest.raises(HTTPException) as error:
            await transfers.confirm(
                session, actor, transfer.source_id, uuid4(), request_time
            )
        assert error.value.status_code == expected
    else:
        assert (
            await transfers.confirm(
                session, actor, transfer.source_id, uuid4(), request_time
            )
            == "completed"
        )
    plan.assert_not_awaited()
    session.add.assert_not_called()
