import asyncio
import uuid

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql

from app.academic.oversight import contains as oversight_contains
from app.core.database import get_session
from app.identity_access.models import now_utc
from app.main import app
from app.students.models import StudentInstitutionRecord
from app.students.repository import matches_student_name
from app.students.schemas import ConductReportIn, StudentIn


def test_academic_record_contract_exposes_family_classroom_metadata():
    schemas = app.openapi()["components"]["schemas"]
    record = schemas["AcademicRecordOut"]["properties"]
    enrollment = schemas["AcademicEnrollmentOut"]["properties"]

    assert record["current_sections"]["items"]["type"] == "string"
    assert record["assessment_grades"]["items"]["$ref"].endswith("/AssessmentGradeOut")
    assert "kind" in schemas["AssessmentGradeOut"]["properties"]
    assert "kind" in schemas["PublishedGradeOut"]["properties"]
    assert enrollment["teacher_names"]["items"]["type"] == "string"
    assert {"type": "string"} in enrollment["subject_name"]["anyOf"]


def test_guardian_review_contract_exposes_only_submitted_response_fields():
    schemas = app.openapi()["components"]["schemas"]
    assert set(schemas["GuardianActivityReviewOut"]["properties"]) == {
        "answers",
        "submission_text",
    }
    assert set(schemas["GuardianAnswerOut"]["properties"]) == {
        "feedback",
        "id",
        "prompt",
        "kind",
        "options",
        "left",
        "right",
        "answer",
        "earned_points",
        "max_points",
    }


def test_student_name_search_normalizes_both_operands_and_escapes_wildcards():
    statement = matches_student_name(r"Sof\%_").compile(dialect=postgresql.dialect())
    sql = str(statement)
    assert sql.count(", NFD)") == 2
    assert "ILIKE" in sql
    assert r"%Sof\\\%\_%" in statement.params.values()


def test_oversight_name_search_ignores_accents_and_case():
    statement = oversight_contains(
        StudentInstitutionRecord.display_name, "sofia mora"
    ).compile(dialect=postgresql.dialect())
    sql = str(statement)
    assert sql.count(", NFD)") == 2
    assert "ILIKE" in sql
    assert "%sofia mora%" in statement.params.values()


def test_student_inputs_are_minimal_and_strict():
    assert StudentIn(display_name="Test Student").linked_user_id is None
    with pytest.raises(ValidationError):
        StudentIn.model_validate({"display_name": "A", "official_grade": 100})


def test_conduct_report_cannot_submit_an_official_penalty():
    data = {
        "category": "serious",
        "occurred_at": now_utc(),
        "description": "  Observed conduct for review.  ",
    }
    assert (
        ConductReportIn.model_validate(data).description
        == "Observed conduct for review."
    )
    with pytest.raises(ValidationError, match="reference_points"):
        ConductReportIn.model_validate({**data, "reference_points": 50})


def test_student_routes_require_supabase_identity(monkeypatch):
    async def unused_database():
        yield None

    monkeypatch.setitem(app.dependency_overrides, get_session, unused_database)
    institution_id = uuid.uuid4()
    with TestClient(app) as client:
        response = client.get(f"/api/v1/institutions/{institution_id}/students")
        conduct_path = f"/api/v1/institutions/{institution_id}/students/{uuid.uuid4()}/conduct-reports"
        conduct_read = client.get(conduct_path)
        conduct_create = client.post(
            conduct_path,
            json={
                "category": "serious",
                "occurred_at": now_utc().isoformat(),
                "description": "Observed conduct for review.",
            },
        )
        section_transfer = client.post(
            f"/api/v1/institutions/{institution_id}/students/{uuid.uuid4()}/sections/transfer",
            json={
                "previous_id": str(uuid.uuid4()),
                "section_id": str(uuid.uuid4()),
                "reason": "Cambio de sección",
            },
        )
    assert response.status_code == 401
    assert conduct_read.status_code == conduct_create.status_code == 401
    assert section_transfer.status_code == 401
    paths = app.openapi()["paths"]
    assert "/api/v1/institutions/{institution_id}/students" in paths
    assert (
        "/api/v1/institutions/{institution_id}/students/{record_id}/enrollments"
        in paths
    )
    assert {path for path in paths if "/students" in path and "transfer" in path} == {
        "/api/v1/institutions/{institution_id}/students/{record_id}/transfer-record",
        "/api/v1/institutions/{institution_id}/students/{record_id}/sections/transfer",
        "/api/v1/institutions/{institution_id}/students/{record_id}/sections/transfer/preview",
    }


def test_guardian_cannot_verify_own_link(monkeypatch):
    from contextlib import nullcontext
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from fastapi import HTTPException

    from app.students import service
    from app.students.schemas import GuardianLinkIn, GuardianLinkUpdate

    actor = uuid.uuid4()
    institution = uuid.uuid4()
    monkeypatch.setattr(service, "require_records_admin", AsyncMock())
    monkeypatch.setattr(
        service.repository,
        "guardian_link",
        AsyncMock(return_value=SimpleNamespace(guardian_user_id=actor)),
    )
    session = SimpleNamespace(begin=nullcontext)
    with pytest.raises(HTTPException) as create_error:
        asyncio.run(
            service.link_guardian(
                session,
                actor,
                institution,
                uuid.uuid4(),
                GuardianLinkIn(
                    guardian_user_id=actor,
                    relationship_type="parent",
                    evidence_ref="demo evidence",
                ),
            )
        )
    assert create_error.value.status_code == 403
    with pytest.raises(HTTPException) as update_error:
        asyncio.run(
            service.update_guardian_link(
                session,
                actor,
                institution,
                uuid.uuid4(),
                GuardianLinkUpdate(
                    relationship_type="parent",
                    evidence_ref="demo evidence",
                    can_view_attendance=True,
                    can_view_grades=True,
                ),
            )
        )
    assert update_error.value.status_code == 403


@pytest.mark.parametrize(
    "active_link,granted", [(False, False), (True, False), (True, True)]
)
def test_guardian_grade_access_requires_active_link_and_explicit_grant(
    monkeypatch, active_link, granted
):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from fastapi import HTTPException

    from app.students import service

    monkeypatch.setattr(service, "require_guardian_access", AsyncMock())
    link = SimpleNamespace(can_view_grades=granted)
    session = SimpleNamespace(
        scalar=AsyncMock(return_value=link if active_link else None)
    )

    async def authorize():
        return await service.require_guardian_link(
            session, uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), grades=True
        )

    if active_link and granted:
        assert asyncio.run(authorize()) is link
    else:
        with pytest.raises(HTTPException) as error:
            asyncio.run(authorize())
        assert error.value.status_code == 403
