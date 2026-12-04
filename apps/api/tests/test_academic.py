import asyncio
import uuid
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import ForeignKeyConstraint, UniqueConstraint

from app.academic import models, repository, schemas, service
from app.core.database import Base, get_session
from app.identity_access.auth import CurrentUser, current_user
from app.main import app


def test_academic_schema_rejects_invalid_period_and_client_scope():
    with pytest.raises(ValueError):
        schemas.PeriodIn(
            program_id=uuid.uuid4(),
            name="First",
            starts_on=date(2027, 2, 1),
            ends_on=date(2027, 1, 1),
        )
    with pytest.raises(ValueError):
        schemas.CampusIn(code="A", name="Campus", institution_id=uuid.uuid4())


def test_cross_institution_and_cross_program_foreign_keys():
    tables = Base.metadata.tables

    def foreign_keys(table: str) -> set[tuple[tuple[str, ...], tuple[str, ...]]]:
        return {
            (
                tuple(column.name for column in constraint.columns),
                tuple(element.target_fullname for element in constraint.elements),
            )
            for constraint in tables[table].constraints
            if isinstance(constraint, ForeignKeyConstraint)
        }

    offering_keys = foreign_keys("course_offerings")
    assert (
        ("program_subject_id", "program_id", "institution_id"),
        (
            "program_subjects.id",
            "program_subjects.program_id",
            "program_subjects.institution_id",
        ),
    ) in offering_keys
    assert (
        ("period_id", "program_id", "institution_id"),
        (
            "academic_periods.id",
            "academic_periods.program_id",
            "academic_periods.institution_id",
        ),
    ) in offering_keys
    assert (
        ("membership_id", "institution_id"),
        ("institution_memberships.id", "institution_memberships.institution_id"),
    ) in foreign_keys("teaching_assignments")
    unique_sets = {
        tuple(column.name for column in constraint.columns)
        for constraint in tables["teaching_assignments"].constraints
        if isinstance(constraint, UniqueConstraint)
    }
    assert ("group_id", "membership_id") in unique_sets
    assert ("group_id",) not in unique_sets


def test_relation_validation_blocks_wrong_program_and_institution(monkeypatch):
    institution_id = uuid.uuid4()
    program_id = uuid.uuid4()
    level_id = uuid.uuid4()
    subject_id = uuid.uuid4()

    async def fake_scoped(_session, model, scope, item_id):
        assert scope == institution_id
        if model is models.Level:
            return SimpleNamespace(program_id=uuid.uuid4())
        if model is models.Subject:
            return SimpleNamespace(id=item_id)
        return None

    monkeypatch.setattr(repository, "scoped", fake_scoped)
    with pytest.raises(HTTPException) as error:
        asyncio.run(
            service.validate_relations(
                AsyncMock(),
                institution_id,
                "program-subjects",
                {
                    "program_id": program_id,
                    "level_id": level_id,
                    "subject_id": subject_id,
                },
            )
        )
    assert error.value.status_code == 422
    with pytest.raises(HTTPException) as error:
        asyncio.run(
            service.validate_relations(
                AsyncMock(), institution_id, "levels", {"program_id": program_id}
            )
        )
    assert error.value.status_code == 422


def test_assignment_requires_active_teacher_role(monkeypatch):
    institution_id = uuid.uuid4()

    async def fake_scoped(_session, model, scope, _item_id):
        assert scope == institution_id
        if model is models.Group:
            return SimpleNamespace(status="active")
        return SimpleNamespace(id=uuid.uuid4(), status="active")

    monkeypatch.setattr(repository, "scoped", fake_scoped)
    session = AsyncMock()
    session.scalar.return_value = uuid.uuid4()
    session.get.return_value = None
    with pytest.raises(HTTPException) as error:
        asyncio.run(
            service.validate_relations(
                session,
                institution_id,
                "teaching-assignments",
                {"group_id": uuid.uuid4(), "membership_id": uuid.uuid4()},
            )
        )
    assert error.value.status_code == 422


def test_academic_api_requires_institution_permission_and_rejects_unknown_fields(
    monkeypatch,
):
    institution_id = uuid.uuid4()
    actor_id = uuid.uuid4()

    async def fake_session():
        yield object()

    app.dependency_overrides[get_session] = fake_session
    app.dependency_overrides[current_user] = lambda: CurrentUser(
        actor_id, "admin@example.test"
    )

    async def denied(_session, _actor_id, _institution_id):
        raise HTTPException(403, "Permission denied")

    monkeypatch.setattr(service, "require_manager", denied)
    try:
        with TestClient(app) as client:
            response = client.get(
                f"/api/v1/institutions/{institution_id}/academic/campuses"
            )
            assert response.status_code == 403
            response = client.post(
                f"/api/v1/institutions/{institution_id}/academic/campuses",
                json={
                    "name": "Campus",
                    "code": "A",
                    "institution_id": str(uuid.uuid4()),
                },
            )
            assert response.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_delete_route_passes_authenticated_actor_and_institution(monkeypatch):
    institution_id = uuid.uuid4()
    item_id = uuid.uuid4()
    actor_id = uuid.uuid4()

    async def fake_session():
        yield object()

    app.dependency_overrides[get_session] = fake_session
    app.dependency_overrides[current_user] = lambda: CurrentUser(
        actor_id, "admin@example.test"
    )
    delete = AsyncMock()
    monkeypatch.setattr(service, "delete", delete)
    try:
        with TestClient(app) as client:
            response = client.delete(
                f"/api/v1/institutions/{institution_id}/academic/levels/{item_id}"
            )
        assert response.status_code == 204
        assert delete.await_args.args[1:] == (
            actor_id,
            institution_id,
            "levels",
            item_id,
        )
    finally:
        app.dependency_overrides.clear()


def test_teacher_group_query_filters_user_institution_and_active_assignment(
    monkeypatch,
):
    institution_id = uuid.uuid4()
    actor_id = uuid.uuid4()

    async def allowed(_session, user_id, scope_id, permission):
        assert (user_id, scope_id, permission) == (
            actor_id,
            institution_id,
            "groups:read_own",
        )

    monkeypatch.setattr(service, "require_institution", allowed)
    session = AsyncMock()
    session.scalars.return_value = SimpleNamespace(all=list)
    asyncio.run(service.own_groups(session, actor_id, institution_id))
    statement = session.scalars.call_args.args[0]
    sql = str(statement.compile(compile_kwargs={"literal_binds": True}))
    assert institution_id.hex in sql
    assert actor_id.hex in sql
    assert "teaching_assignments.status = 'active'" in sql
    assert "institution_memberships.status = 'active'" in sql


@pytest.mark.parametrize(
    ("mode", "allowed"),
    [("course_based", True), ("hybrid", True), ("section_based", False), (None, False)],
)
def test_only_course_or_hybrid_subject_can_omit_level(monkeypatch, mode, allowed):
    institution, program, subject = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()

    async def scoped(_session, model, scope, item):
        assert scope == institution
        if model is models.Program and item == program:
            return SimpleNamespace(organization_mode=mode)
        if model is models.Subject and item == subject:
            return SimpleNamespace(organization_item_id=None)
        return None

    monkeypatch.setattr(repository, "scoped", scoped)
    operation = service.validate_relations(
        AsyncMock(),
        institution,
        "program-subjects",
        schemas.ProgramSubjectIn(program_id=program, subject_id=subject).model_dump(),
    )
    if allowed:
        asyncio.run(operation)
    else:
        with pytest.raises(HTTPException, match="requires a level"):
            asyncio.run(operation)


def test_section_group_checks_period_grade_and_tenant(monkeypatch):
    institution, group, section, offering, subject, period, program, level = (
        uuid.uuid4() for _ in range(8)
    )
    target = SimpleNamespace(
        program_id=program,
        period_id=period,
        program_subject_id=subject,
        status="active",
    )
    rows = {
        (models.Section, section): SimpleNamespace(
            program_id=program, period_id=period, level_id=level, status="active"
        ),
        (models.Group, group): SimpleNamespace(offering_id=offering, status="active"),
        (models.Offering, offering): target,
        (models.Period, period): SimpleNamespace(status="active"),
        (models.ProgramSubject, subject): SimpleNamespace(level_id=level),
    }

    async def scoped(_session, model, scope, item):
        return rows.get((model, item)) if scope == institution else None

    async def validate(scope):
        return await service.validate_relations(
            AsyncMock(),
            scope,
            "section-groups",
            {"section_id": section, "group_id": group},
        )

    monkeypatch.setattr(repository, "scoped", scoped)
    asyncio.run(validate(institution))
    with pytest.raises(HTTPException, match="unavailable"):
        asyncio.run(validate(uuid.uuid4()))
    rows[(models.ProgramSubject, subject)].level_id = uuid.uuid4()
    with pytest.raises(HTTPException, match="incompatible"):
        asyncio.run(validate(institution))
    rows[(models.ProgramSubject, subject)].level_id = level
    target.period_id = uuid.uuid4()
    with pytest.raises(HTTPException, match="incompatible"):
        asyncio.run(validate(institution))
