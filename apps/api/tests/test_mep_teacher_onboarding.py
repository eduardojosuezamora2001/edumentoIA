import uuid
from datetime import timedelta, timezone
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.identity_access.models import now_utc
from app.tenancy.mep_teacher_onboarding import (
    MepTeacherOnboardingIn,
    activation_token,
    send_activation_email,
    valid_token,
)


def test_mep_teacher_registration_normalizes_sensitive_identifiers():
    body = MepTeacherOnboardingIn.model_validate(
        {
            "full_name": "  María Vargas  ",
            "identity_number": " 1-2345-6789 ",
            "birth_date": "1988-01-01",
            "personal_email": "Teacher.Contact@example.test",
        }
    )

    assert body.full_name == "María Vargas"
    assert body.identity_number == "123456789"
    assert body.personal_email == "teacher.contact@example.test"


def test_mep_teacher_registration_rejects_underage_applicants():
    today = now_utc().astimezone(timezone(timedelta(hours=-6))).date()
    birth_date = today - timedelta(days=17 * 365)

    with pytest.raises(ValidationError):
        MepTeacherOnboardingIn.model_validate(
            {
                "full_name": "María Vargas",
                "identity_number": "123456789",
                "birth_date": birth_date,
                "personal_email": "teacher.contact@example.test",
            }
        )


def test_mep_teacher_registration_does_not_accept_client_selected_roles():
    with pytest.raises(ValidationError):
        MepTeacherOnboardingIn.model_validate(
            {
                "full_name": "María Vargas",
                "identity_number": "123456789",
                "birth_date": "1988-01-01",
                "personal_email": "teacher.contact@example.test",
                "role": "administrator",
            }
        )


def test_mep_teacher_activation_token_expires_and_is_one_time():
    item = SimpleNamespace(
        id=uuid.uuid4(),
        expires_at=now_utc() + timedelta(hours=1),
        user_id=None,
    )
    token = activation_token(item, "a" * 32)

    assert valid_token(item, token, "a" * 32)
    item.user_id = uuid.uuid4()
    assert not valid_token(item, token, "a" * 32)


def test_mep_teacher_activation_email_has_login_and_password_setup_link(monkeypatch):
    sent = []

    class FakeSMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def send_message(self, message):
            sent.append(message)

    monkeypatch.setattr("app.tenancy.mep_teacher_onboarding.smtplib.SMTP_SSL", FakeSMTP)
    item = SimpleNamespace(login_email="docente-123@mep.go.cr")
    settings = SimpleNamespace(
        enrollment_email_from="noreply@example.test",
        enrollment_activation_origin="https://app.example.test",
        enrollment_smtp_host="smtp.example.test",
        enrollment_smtp_port=465,
        enrollment_smtp_username=None,
        enrollment_smtp_password=None,
    )

    send_activation_email(settings, "personal@example.test", item, "abc.token")

    assert len(sent) == 1
    message = sent[0]
    assert message["To"] == "personal@example.test"
    assert (
        "docente-123@mep.go.cr"
        in message.get_body(preferencelist=("plain",)).get_content()
    )
    html_body = message.get_body(preferencelist=("html",)).get_content()
    assert "https://app.example.test/activate#abc.token" in html_body
    assert "Activar cuenta y crear contraseña" in html_body
