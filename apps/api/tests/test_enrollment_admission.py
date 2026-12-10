from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.database import get_session
from app.identity_access.auth import CurrentUser, current_user
from app.main import create_app
from app.students import enrollment_admission as admission
from app.students.models import EnrollmentActivation


@pytest.mark.parametrize("acceptance", [{}, {"privacy_accepted": False}])
def test_activation_requires_privacy_acceptance(acceptance):
    payload = {"token": f"{'a' * 32}.{'b' * 64}", "password": "example-password"}
    with pytest.raises(ValidationError):
        admission.ActivateIn.model_validate({**payload, **acceptance})
    assert admission.ActivateIn.model_validate({**payload, "privacy_accepted": True})


@pytest.fixture(autouse=True)
def enrollment_date(monkeypatch):
    monkeypatch.setattr(
        admission, "now_utc", lambda: datetime(2026, 12, 7, 16, tzinfo=UTC)
    )


def student(identity, birth="2012-01-01"):
    return {
        "name": "Persona Estudiante",
        "identity_number": identity,
        "birth_date": birth,
        "section_id": uuid4(),
    }


def family(*children):
    return {
        "batch_id": uuid4(),
        "verified": True,
        "guardian": {
            "name": "Persona Encargada",
            "email": "familia@example.test",
            "identity_number": "4-1234-5678",
        },
        "students": [{**child, "relationship": "Madre"} for child in children],
    }


def test_resident_guardian_can_register_siblings():
    result = admission.AdmissionIn.model_validate(
        family(student("1-1234"), student("2-1234"))
    )
    assert len(result.students) == 2


@pytest.mark.parametrize(
    ("birth", "allowed"),
    [
        ("2021-12-07", True),
        ("2021-12-08", False),
        ("2008-12-08", True),
        ("2008-12-07", False),
    ],
)
def test_minor_age_limits(birth, allowed):
    payload = family(student("11234", birth))
    if allowed:
        assert admission.AdmissionIn.model_validate(payload).students
    else:
        with pytest.raises(ValidationError) as exc:
            admission.AdmissionIn.model_validate(payload)
        assert exc.value.errors()[0]["loc"] == ("students", 0, "birth_date")


def test_enrollment_api_returns_field_paths_without_submitted_values():
    app = create_app()
    app.dependency_overrides[get_session] = lambda: None
    app.dependency_overrides[current_user] = lambda: CurrentUser(uuid4(), None)
    payload = family(student("11234"), student("21234", "2023-01-01"))
    payload["verified"] = False
    with TestClient(app) as client:
        response = client.post(
            f"/api/v1/institutions/{uuid4()}/in-person-enrollments",
            json=admission.AdmissionIn.model_construct(**payload).model_dump(
                mode="json", warnings=False
            ),
        )
    assert response.status_code == 422
    assert response.json()["detail"] == [
        {"loc": ["body", "verified"], "type": "enrollment_verification"},
        {"loc": ["body", "students", 1, "birth_date"], "type": "enrollment_minor_age"},
    ]


def test_identification_format_cannot_create_duplicate_student():
    with pytest.raises(ValidationError):
        admission.AdmissionIn.model_validate(
            family(student("1-1234"), student("11234"))
        )


def test_minor_requires_verified_relationship():
    data = family(student("1-1234"))
    data["students"][0]["relationship"] = None
    with pytest.raises(ValidationError):
        admission.AdmissionIn.model_validate(data)


def test_section_can_be_pending_and_evidence_text_is_rejected():
    data = family(student("1-1234"))
    data["students"][0]["section_id"] = None
    assert admission.AdmissionIn.model_validate(data).students[0].section_id is None
    data["students"][0]["evidence_ref"] = "Texto fuera de contrato"
    with pytest.raises(ValidationError):
        admission.AdmissionIn.model_validate(data)


def test_adult_enrolls_without_guardian():
    data = {
        "batch_id": uuid4(),
        "verified": True,
        "adult_email": "estudiante@example.test",
        "students": [student("1-1234", "2008-12-07")],
    }
    assert admission.AdmissionIn.model_validate(data).guardian is None
    data["students"] = [student("1-1234", "2008-12-08")]
    with pytest.raises(ValidationError):
        admission.AdmissionIn.model_validate(data)
    assert admission.is_adult(date(2008, 2, 29), date(2026, 3, 1))


def test_tokens_are_individual_and_expiry_changes_signature():
    expiry = admission.now_utc() + timedelta(days=2)
    first = EnrollmentActivation(id=uuid4(), expires_at=expiry)
    second = EnrollmentActivation(id=uuid4(), expires_at=expiry)
    secret = "test-only-key" * 4
    original = admission.activation_token(first, secret)
    assert admission.activation_token(second, secret) != original
    first.expires_at += timedelta(seconds=1)
    assert admission.activation_token(first, secret) != original


def test_activation_name_requires_an_unused_unexpired_signed_link():
    item = EnrollmentActivation(
        id=uuid4(), expires_at=admission.now_utc() + timedelta(days=1)
    )
    key = "test-only-key" * 4
    token = admission.activation_token(item, key)
    assert admission.valid_activation(item, token, key)
    assert not admission.valid_activation(item, token, "different-key")
    item.user_id = uuid4()
    assert not admission.valid_activation(item, token, key)
    item.user_id = None
    item.expires_at = admission.now_utc()
    assert not admission.valid_activation(
        item, admission.activation_token(item, key), key
    )


def test_admission_checks_institution_permission_before_sending(monkeypatch):
    app = create_app()
    institution, user = uuid4(), uuid4()

    class Session:
        def begin(self):
            return self

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

    async def deny(session, actor, target):
        assert actor == user and target == institution
        raise HTTPException(403, "Permission denied")

    def delivery_must_not_run():
        pytest.fail("Mail setup was checked before institution authorization")

    app.dependency_overrides[get_session] = Session
    app.dependency_overrides[current_user] = lambda: CurrentUser(user, None)
    monkeypatch.setattr(admission, "require_manager", deny)
    monkeypatch.setattr(admission, "delivery_settings", delivery_must_not_run)
    with TestClient(app) as client:
        body = admission.AdmissionIn.model_validate(family(student("11234")))
        response = client.post(
            f"/api/v1/institutions/{institution}/in-person-enrollments",
            json=body.model_dump(mode="json"),
        )
    assert response.status_code == 403
