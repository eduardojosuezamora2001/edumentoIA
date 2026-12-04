import asyncio
import importlib.util
import io
import uuid
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.identity_access.models import now_utc
from app.insights import recommendation_worker, retention, schemas, service
from app.insights import router as insights_router


def test_browser_event_and_coverage_inputs_are_bounded():
    with pytest.raises(ValidationError):
        schemas.BrowserEventIn(client_event_id=uuid.uuid4(), kind="autosave_failed")
    with pytest.raises(ValidationError):
        schemas.BrowserEventIn(
            client_event_id=uuid.uuid4(), kind="hidden", error_code="network"
        )
    with pytest.raises(ValidationError):
        schemas.BrowserEventIn(client_event_id=uuid.uuid4(), kind="camera_frame")
    with pytest.raises(ValidationError):
        schemas.CoverageLinkIn(version_id=uuid.uuid4(), objective_index=0)
    with pytest.raises(ValidationError):
        schemas.CoverageLinkIn(
            version_id=uuid.uuid4(),
            objective_index=0,
            activity_id=uuid.uuid4(),
            plan_id=uuid.uuid4(),
        )


def test_suggestions_must_reference_authorized_objectives():
    accepted = recommendation_worker.validate_result(
        {
            "suggestions": [
                {
                    "objective_index": 2,
                    "kind": "review",
                    "title": "Review topic",
                    "rationale": "Aggregate outcomes require review.",
                    "proposed_action": "Discuss the objective with the group.",
                }
            ]
        },
        {2},
    )
    assert accepted["suggestions"][0]["objective_index"] == 2
    with pytest.raises(ValueError, match="invalid_objective"):
        recommendation_worker.validate_result(accepted, {1})
    with pytest.raises(ValidationError):
        recommendation_worker.validate_result(
            {"suggestions": [{"title": "<script>"}]}, {2}
        )


def test_attempt_access_requires_owner_or_authorized_group(monkeypatch):
    institution, actor, owner, attempt_id, group_id = [uuid.uuid4() for _ in range(5)]
    attempt = SimpleNamespace(id=attempt_id, student_id=owner, activity_id=uuid.uuid4())
    activity = SimpleNamespace(group_id=group_id, content={"kind": "exam"})
    monkeypatch.setattr(service.repo, "attempt", AsyncMock(return_value=attempt))
    monkeypatch.setattr(service.repo, "activity", AsyncMock(return_value=activity))
    monkeypatch.setattr(service, "group_access", AsyncMock(return_value=False))

    async def scenario():
        with pytest.raises(HTTPException) as denied:
            await service.accessible_attempt(
                MagicMock(), actor, institution, attempt_id
            )
        assert denied.value.status_code == 404
        with pytest.raises(HTTPException) as teacher_denied:
            await service.accessible_attempt(
                MagicMock(), owner, institution, attempt_id, teacher_only=True
            )
        assert teacher_denied.value.status_code == 403
        result = await service.accessible_attempt(
            MagicMock(), owner, institution, attempt_id
        )
        assert result[0] is attempt and result[2] is False

    asyncio.run(scenario())


def test_monitor_snapshot_excludes_answers_and_uses_server_clock(monkeypatch):
    institution, actor, activity_id, attempt_id, student = [
        uuid.uuid4() for _ in range(5)
    ]
    activity = SimpleNamespace(
        id=activity_id, content={"title": "Exam", "snapshots": [1, 2]}
    )
    now = now_utc()
    attempt = SimpleNamespace(
        id=attempt_id,
        student_id=student,
        status="in_progress",
        started_at=now,
        expires_at=now + timedelta(minutes=10),
        answers={"secret": "answer"},
        grades={},
    )
    event = SimpleNamespace(attempt_id=attempt_id, observed_at=now, kind="heartbeat")
    query_result = SimpleNamespace(all=lambda: [event])
    session = SimpleNamespace(scalars=AsyncMock(return_value=query_result))
    monkeypatch.setattr(service, "teacher_activity", AsyncMock(return_value=activity))
    monkeypatch.setattr(
        service.repo, "attempts_for_activity", AsyncMock(return_value=[attempt])
    )
    monkeypatch.setattr(
        service.repo, "display_names", AsyncMock(return_value={student: "Student"})
    )
    result = asyncio.run(
        service.monitoring_snapshot(session, actor, institution, activity_id)
    )
    assert result.attempts[0].connectivity == "online"
    assert result.attempts[0].answered == 1
    assert result.attempts[0].total_questions == 2
    assert result.attempts[0].remaining_seconds <= 600
    assert "secret" not in result.model_dump_json()
    assert "answers" not in result.model_dump_json()


def test_event_rate_limit_does_not_create_or_penalize(monkeypatch):
    institution, student, attempt_id, activity_id = [uuid.uuid4() for _ in range(4)]
    now = now_utc()
    attempt = SimpleNamespace(
        id=attempt_id,
        student_id=student,
        status="in_progress",
        expires_at=now + timedelta(minutes=10),
    )
    session = MagicMock()
    session.add = MagicMock()
    session.flush = AsyncMock()
    monkeypatch.setattr(
        service,
        "accessible_attempt",
        AsyncMock(return_value=(attempt, SimpleNamespace(id=activity_id), False)),
    )
    monkeypatch.setattr(
        service.repo, "event_by_client_id", AsyncMock(return_value=None)
    )
    monkeypatch.setattr(service.repo, "event_count_since", AsyncMock(return_value=60))
    data = schemas.BrowserEventIn(client_event_id=uuid.uuid4(), kind="blur")

    async def scenario():
        with pytest.raises(HTTPException) as denied:
            await service.record_event(session, student, institution, attempt_id, data)
        assert denied.value.status_code == 429

    asyncio.run(scenario())
    session.add.assert_not_called()
    assert attempt.status == "in_progress"


def test_migration_and_orm_have_matching_tenant_constraints():
    from sqlalchemy import ForeignKeyConstraint

    from app.classroom.models import Attempt
    from app.documents_rag.models import Plan
    from app.insights.models import (
        CoverageLink,
        IncidentReview,
        MonitoringEvent,
        RecommendationJob,
    )

    def targets(table):
        return {
            tuple(sorted(column.target_fullname for column in constraint.elements))
            for constraint in table.constraints
            if isinstance(constraint, ForeignKeyConstraint)
        }

    assert ("assessment_attempts.id", "assessment_attempts.institution_id") in targets(
        MonitoringEvent.__table__
    )
    assert ("assessment_attempts.id", "assessment_attempts.institution_id") in targets(
        IncidentReview.__table__
    )
    assert ("class_groups.id", "class_groups.institution_id") in targets(
        CoverageLink.__table__
    )
    assert ("class_groups.id", "class_groups.institution_id") in targets(
        RecommendationJob.__table__
    )
    assert {"id", "institution_id"} in [
        set(c.columns.keys()) for c in Attempt.__table__.constraints
    ]
    assert {"id", "institution_id"} in [
        set(c.columns.keys()) for c in Plan.__table__.constraints
    ]


def test_phase5_migration_renders_postgres_sql_without_executing_ddl():
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    path = (
        Path(__file__).resolve().parents[1]
        / "alembic/versions/6b8f4a2c9d10_phase5_monitoring_insights.py"
    )
    spec = importlib.util.spec_from_file_location("phase5_migration", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    output = io.StringIO()
    context = MigrationContext.configure(
        dialect_name="postgresql", opts={"as_sql": True, "output_buffer": output}
    )
    with Operations.context(context):
        module.upgrade()
    sql = output.getvalue()
    for table in (
        "exam_monitoring_events",
        "exam_incident_reviews",
        "curriculum_coverage_links",
        "educational_recommendation_jobs",
    ):
        assert f"CREATE TABLE {table}" in sql
        assert f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY" in sql
        assert f"REVOKE ALL ON {table} FROM anon, authenticated" in sql


def test_phase5_migration_in_rolled_back_supabase_schema(monkeypatch):
    """Validate real PostgreSQL DDL in a random schema, then roll back everything."""
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from app.academic import models as academic
    from app.classroom import models as classroom
    from app.core.config import get_settings
    from app.core.database import Base
    from app.documents_rag import models as rag_models
    from app.identity_access.models import (
        InstitutionMembership,
        InstitutionMembershipRole,
        Profile,
        Role,
        RolePermission,
    )
    from app.insights.models import (
        CoverageLink,
        IncidentReview,
        MonitoringEvent,
        RecommendationJob,
    )
    from app.students import models as students
    from app.tenancy.models import GoverningOrganization, Institution

    settings = get_settings()
    if not settings.database_url or settings.app_env not in ("local", "test"):
        pytest.skip("Requires an authorized Supabase PostgreSQL test connection")

    phase5 = {
        table.name
        for table in (
            CoverageLink.__table__,
            IncidentReview.__table__,
            MonitoringEvent.__table__,
            RecommendationJob.__table__,
        )
    }
    needed = {
        "assessment_attempts",
        "lesson_plans",
        "class_groups",
        "classroom_activities",
        "curriculum_document_versions",
        "profiles",
        "institution_membership_roles",
        "role_permissions",
        "teaching_assignments",
        "student_institution_records",
        "enrollments",
        "classroom_participants",
        "administrative_audit_events",
        "rag_daily_usage",
        "curriculum_adoptions",
        "activity_submissions",
        "attendance_entries",
        "document_processing_jobs",
        "rag_conversations",
        "rag_messages",
        "question_generation_jobs",
        "classroom_attachments",
    }
    while True:
        dependencies = {
            fk.column.table.name
            for name in needed
            for fk in Base.metadata.tables[name].foreign_keys
        }
        expanded = needed | dependencies
        if expanded == needed:
            break
        needed = expanded
    assert not needed & phase5

    async def scenario():
        monkeypatch.setattr(settings, "ai_api_url", "https://provider.example.test")
        monkeypatch.setattr(settings, "ai_chat_model", "test-model")
        monkeypatch.setattr(settings, "ai_input_cost_per_million_usd", Decimal(1))
        monkeypatch.setattr(settings, "ai_output_cost_per_million_usd", Decimal(2))
        engine = create_async_engine(settings.database_url)
        schema = "phase5_test_" + uuid.uuid4().hex
        try:
            async with engine.connect() as connection:
                transaction = await connection.begin()
                try:
                    await connection.execute(text(f'CREATE SCHEMA "{schema}"'))
                    scoped = await connection.execution_options(
                        schema_translate_map={None: schema}
                    )
                    await connection.execute(
                        text(
                            f'SET LOCAL search_path TO "{schema}", extensions, pg_catalog'
                        )
                    )
                    tables = [
                        table
                        for table in Base.metadata.sorted_tables
                        if table.name in needed
                    ]
                    await scoped.run_sync(
                        lambda sync: Base.metadata.create_all(sync, tables=tables)
                    )
                    for table in ("assessment_attempts", "lesson_plans"):
                        name = await connection.scalar(
                            text(
                                "SELECT conname FROM pg_constraint "
                                "WHERE conrelid = to_regclass(:table) AND contype='u' "
                                "AND pg_get_constraintdef(oid) = 'UNIQUE (id, institution_id)'"
                            ),
                            {"table": table},
                        )
                        assert name and name.replace("_", "").isalnum()
                        await connection.execute(
                            text(f'ALTER TABLE {table} DROP CONSTRAINT "{name}"')
                        )

                    def migrate(sync):
                        path = (
                            Path(__file__).resolve().parents[1]
                            / "alembic/versions/6b8f4a2c9d10_phase5_monitoring_insights.py"
                        )
                        spec = importlib.util.spec_from_file_location(
                            "phase5_migration_live", path
                        )
                        assert spec and spec.loader
                        module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(module)
                        with Operations.context(MigrationContext.configure(sync)):
                            module.upgrade()

                    await scoped.run_sync(migrate)
                    count = await connection.scalar(
                        text(
                            "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                            "WHERE n.nspname=:schema AND c.relrowsecurity "
                            "AND c.relname IN ('exam_monitoring_events','exam_incident_reviews',"
                            "'curriculum_coverage_links','educational_recommendation_jobs')"
                        ),
                        {"schema": schema},
                    )
                    assert count == 4
                    factory = async_sessionmaker(
                        scoped,
                        expire_on_commit=False,
                        join_transaction_mode="create_savepoint",
                    )
                    teacher, student = uuid.uuid4(), uuid.uuid4()
                    tenant, other_tenant = uuid.uuid4(), uuid.uuid4()
                    group_id, activity_id, attempt_id = [uuid.uuid4() for _ in range(3)]
                    async with factory.begin() as session:
                        session.add_all(
                            [
                                Profile(id=teacher, email="teacher@example.test"),
                                Profile(id=student, email="student@example.test"),
                            ]
                        )
                        organization = GoverningOrganization(
                            name="Synthetic organization",
                            evidence_ref="test",
                            organization_type="OTHER",
                            status="active",
                        )
                        session.add(organization)
                        await session.flush()
                        session.add_all(
                            [
                                Institution(
                                    id=institution,
                                    governing_organization_id=organization.id,
                                    name="Synthetic institution",
                                    institution_type="test",
                                    creation_key=uuid.uuid4(),
                                    created_by=teacher,
                                    status="active",
                                )
                                for institution in (tenant, other_tenant)
                            ]
                        )
                        await session.flush()
                        membership = InstitutionMembership(
                            institution_id=tenant, user_id=teacher
                        )
                        student_membership = InstitutionMembership(
                            institution_id=tenant, user_id=student
                        )
                        role = Role(name="phase5_teacher", scope_type="institution")
                        student_role = Role(name="student", scope_type="institution")
                        session.add_all(
                            [membership, student_membership, role, student_role]
                        )
                        await session.flush()
                        session.add_all(
                            [
                                InstitutionMembershipRole(
                                    membership_id=membership.id, role_id=role.id
                                ),
                                RolePermission(
                                    role_id=role.id, permission="classroom:teach"
                                ),
                                RolePermission(
                                    role_id=role.id, permission="curriculum:read"
                                ),
                                RolePermission(
                                    role_id=role.id, permission="academic:manage"
                                ),
                                InstitutionMembershipRole(
                                    membership_id=student_membership.id,
                                    role_id=student_role.id,
                                ),
                            ]
                        )
                        campus = academic.Campus(
                            institution_id=tenant, code="C", name="Campus"
                        )
                        program = academic.Program(
                            institution_id=tenant,
                            code="P",
                            name="Program",
                            kind="formal",
                            modality="onsite",
                            duration_unit="period",
                            duration_value=1,
                            status="active",
                        )
                        subject = academic.Subject(
                            institution_id=tenant, code="S", name="Subject"
                        )
                        session.add_all([campus, program, subject])
                        await session.flush()
                        document = rag_models.Document(
                            institution_id=tenant,
                            owner_id=teacher,
                            title="Synthetic curriculum",
                            scope="institutional",
                            provenance="Synthetic test only",
                            license="Synthetic test only",
                            subject_id=subject.id,
                        )
                        session.add(document)
                        await session.flush()
                        version = rag_models.Version(
                            institution_id=tenant,
                            document_id=document.id,
                            number=1,
                            checksum="a" * 64,
                            object_key=f"synthetic/{uuid.uuid4()}.pdf",
                            size=100,
                            status="published",
                            proposal={
                                "items": [
                                    {"kind": "objective", "label": "Objective one"},
                                    {"kind": "objective", "label": "Objective two"},
                                ]
                            },
                        )
                        session.add(version)
                        await session.flush()
                        session.add(
                            rag_models.Job(
                                version_id=version.id,
                                status="done",
                                metrics={
                                    "embedding_requests": 2,
                                    "generation_requests": 1,
                                    "input_tokens": 20,
                                    "output_tokens": 5,
                                    "elapsed_seconds": 2.1,
                                },
                            )
                        )
                        level = academic.Level(
                            institution_id=tenant,
                            program_id=program.id,
                            name="Level",
                            position=1,
                        )
                        period = academic.Period(
                            institution_id=tenant,
                            program_id=program.id,
                            name="Period",
                            status="active",
                            starts_on=now_utc().date() - timedelta(days=1),
                            ends_on=now_utc().date() + timedelta(days=30),
                        )
                        session.add_all([level, period])
                        await session.flush()
                        subject_link = academic.ProgramSubject(
                            institution_id=tenant,
                            program_id=program.id,
                            level_id=level.id,
                            subject_id=subject.id,
                        )
                        session.add(subject_link)
                        await session.flush()
                        offering = academic.Offering(
                            institution_id=tenant,
                            program_subject_id=subject_link.id,
                            program_id=program.id,
                            period_id=period.id,
                            status="active",
                        )
                        session.add(offering)
                        await session.flush()
                        session.add(
                            academic.Group(
                                id=group_id,
                                institution_id=tenant,
                                offering_id=offering.id,
                                campus_id=campus.id,
                                code="G",
                                capacity=20,
                                status="active",
                            )
                        )
                        await session.flush()
                        session.add(
                            academic.TeachingAssignment(
                                institution_id=tenant,
                                group_id=group_id,
                                membership_id=membership.id,
                                assigned_by=teacher,
                            )
                        )
                        session.add(
                            classroom.Participant(
                                institution_id=tenant,
                                group_id=group_id,
                                membership_id=student_membership.id,
                            )
                        )
                        student_entity = students.Student()
                        session.add(student_entity)
                        await session.flush()
                        record = students.StudentInstitutionRecord(
                            institution_id=tenant,
                            student_id=student_entity.id,
                            linked_user_id=student,
                            display_name="Synthetic student",
                        )
                        session.add(record)
                        await session.flush()
                        session.add(
                            students.Enrollment(
                                institution_id=tenant,
                                record_id=record.id,
                                group_id=group_id,
                            )
                        )
                        session.add(
                            classroom.Activity(
                                id=activity_id,
                                institution_id=tenant,
                                group_id=group_id,
                                author_id=teacher,
                                status="published",
                                content={
                                    "kind": "exam",
                                    "title": "Synthetic exam",
                                    "snapshots": [{"points": "10"}],
                                },
                            )
                        )
                        await session.flush()
                        session.add(
                            classroom.Attempt(
                                id=attempt_id,
                                institution_id=tenant,
                                activity_id=activity_id,
                                student_id=student,
                                number=1,
                                expires_at=now_utc() + timedelta(minutes=30),
                                answers={"private": "answer"},
                                grades={},
                            )
                        )
                    async with factory() as session:
                        snapshot = await service.monitoring_snapshot(
                            session, teacher, tenant, activity_id
                        )
                        assert snapshot.attempts[0].answered == 1
                        assert "private" not in snapshot.model_dump_json()
                        with pytest.raises(HTTPException) as denied:
                            await service.monitoring_snapshot(
                                session, teacher, other_tenant, activity_id
                            )
                        assert denied.value.status_code in (403, 404)
                    client_event_id = uuid.uuid4()
                    async with factory() as session:
                        signal = await service.record_event(
                            session,
                            student,
                            tenant,
                            attempt_id,
                            schemas.BrowserEventIn(
                                client_event_id=client_event_id, kind="offline"
                            ),
                        )
                        signal_id = signal.id
                    async with factory() as session:
                        retry = await service.record_event(
                            session,
                            student,
                            tenant,
                            attempt_id,
                            schemas.BrowserEventIn(
                                client_event_id=client_event_id, kind="offline"
                            ),
                        )
                        assert retry.id == signal_id
                    async with factory() as session:
                        review = await service.review_incident(
                            session,
                            teacher,
                            tenant,
                            attempt_id,
                            schemas.ReviewIn(
                                event_id=signal_id,
                                classification="inconclusive",
                                observation="Connection interrupted",
                            ),
                        )
                        assert review.event_id == signal_id
                    async with factory() as session:
                        history = await service.list_events(
                            session,
                            teacher,
                            tenant,
                            attempt_id,
                            kind="offline",
                            since=None,
                            until=None,
                            limit=10,
                        )
                        assert [item.id for item in history] == [signal_id]
                        persisted = await session.get(classroom.Attempt, attempt_id)
                        assert persisted.status == "in_progress"
                    async with factory() as session:
                        before = await service.coverage(
                            session, teacher, tenant, group_id, version.id
                        )
                        assert before.unlinked_count == 2
                    async with factory() as session:
                        await service.link_coverage(
                            session,
                            teacher,
                            tenant,
                            group_id,
                            schemas.CoverageLinkIn(
                                version_id=version.id,
                                objective_index=0,
                                activity_id=activity_id,
                            ),
                        )
                    async with factory() as session:
                        after = await service.coverage(
                            session, teacher, tenant, group_id, version.id
                        )
                        assert after.linked_activity_count == 1
                        assert after.unlinked_count == 1
                    async with factory() as session:
                        job = await service.request_recommendation(
                            session,
                            teacher,
                            tenant,
                            group_id,
                            schemas.RecommendationIn(
                                request_id=uuid.uuid4(), version_id=version.id
                            ),
                        )
                        assert job.status == "queued"
                        assert "student" not in str(job.request).lower()

                    class SyntheticProvider:
                        async def generate(self, _system, _request):
                            return {
                                "suggestions": [
                                    {
                                        "objective_index": 1,
                                        "kind": "review",
                                        "title": "Review objective two",
                                        "rationale": "Documented coverage is still missing.",
                                        "proposed_action": "Discuss the objective with the group.",
                                    }
                                ]
                            }, {"prompt_tokens": 100, "completion_tokens": 40}

                    claimed = await recommendation_worker.claim(factory)
                    assert claimed and claimed[0] == job.id
                    await recommendation_worker.run_job(
                        factory, claimed, provider=SyntheticProvider()
                    )
                    async with factory() as session:
                        ready = await service.recommendation(
                            session, teacher, tenant, job.id
                        )
                        assert ready.status == "ready"
                        assert ready.result["suggestions"][0]["objective_index"] == 1
                    async with factory() as session:
                        reviewed = await service.review_recommendation(
                            session,
                            teacher,
                            tenant,
                            job.id,
                            schemas.RecommendationReviewIn(
                                decision="accepted",
                                note="Reviewed synthetic suggestion",
                            ),
                        )
                        assert reviewed.review_status == "accepted"
                    async with factory() as session:
                        usage = await service.operational_usage(
                            session,
                            teacher,
                            tenant,
                            now_utc().date(),
                            now_utc().date(),
                        )
                        assert usage["provider_requests"] == 4
                        assert usage["input_tokens"] == 120
                        assert usage["output_tokens"] == 45
                        assert usage["estimated_provider_cost_usd"] == 0.0002
                    async with factory.begin() as session:
                        obsolete = MonitoringEvent(
                            institution_id=tenant,
                            attempt_id=attempt_id,
                            kind="heartbeat",
                            source="browser",
                            client_event_id=uuid.uuid4(),
                            metadata_={},
                            observed_at=now_utc() - timedelta(days=2),
                        )
                        session.add(obsolete)
                        await session.flush()
                        obsolete_id = obsolete.id
                    monkeypatch.setattr(settings, "monitoring_event_retention_days", 1)
                    assert await retention.prune_unreviewed_events(factory) == 1
                    async with factory() as session:
                        assert await session.get(MonitoringEvent, obsolete_id) is None
                        assert await session.get(MonitoringEvent, signal_id) is not None
                finally:
                    await transaction.rollback()
        finally:
            await engine.dispose()

    asyncio.run(scenario())


def test_group_analytics_uses_only_released_results(monkeypatch):
    institution, actor, group_id, subject_id, period_id, exam_id, assignment_id = [
        uuid.uuid4() for _ in range(7)
    ]
    group = SimpleNamespace(offering_id=uuid.uuid4())
    offering = SimpleNamespace(program_subject_id=uuid.uuid4(), period_id=period_id)
    subject = SimpleNamespace(subject_id=subject_id)
    exam = SimpleNamespace(
        id=exam_id,
        status="published",
        content={"kind": "exam", "snapshots": [{"points": "10"}]},
    )
    assignment = SimpleNamespace(
        id=assignment_id, status="published", content={"kind": "assignment"}
    )
    now = now_utc()
    attempts = [
        SimpleNamespace(
            activity_id=exam_id,
            student_id=uuid.uuid4(),
            status="released",
            grades={"question": {"points": "8"}},
            submitted_at=now,
            started_at=now,
        ),
        SimpleNamespace(
            activity_id=exam_id,
            student_id=uuid.uuid4(),
            status="graded",
            grades={"question": {"points": "1"}},
            submitted_at=now,
            started_at=now,
        ),
    ]
    monkeypatch.setattr(service, "staff_group_access", AsyncMock(return_value=group))
    monkeypatch.setattr(
        service.repo, "group_activities", AsyncMock(return_value=[exam, assignment])
    )
    monkeypatch.setattr(
        service.repo, "group_attempts", AsyncMock(return_value=attempts)
    )
    monkeypatch.setattr(
        service.repo, "active_enrollment_count", AsyncMock(return_value=3)
    )
    monkeypatch.setattr(service.repo, "group_submissions", AsyncMock(return_value=2))
    monkeypatch.setattr(
        service.repo,
        "attendance_counts",
        AsyncMock(return_value={"present": 2, "absent": 1}),
    )
    session = SimpleNamespace(get=AsyncMock(side_effect=[offering, subject]))
    result = asyncio.run(service.group_analytics(session, actor, institution, group_id))
    assert result.average_released_percent == 80
    assert result.result_distribution["75-100"] == 1
    assert result.result_distribution["0-24"] == 0
    assert result.students_with_attempts == 2
    assert result.delivery_rate_percent == 66.67
    assert result.attendance == {"present": 2, "absent": 1}


@pytest.mark.parametrize("revoked", [False, True])
def test_live_stream_rechecks_permission_each_update(monkeypatch, revoked):
    institution, activity, teacher = [uuid.uuid4() for _ in range(3)]
    snapshot = schemas.MonitoringSnapshot(
        activity_id=activity, title="Exam", server_time=now_utc(), attempts=[]
    )
    checked = AsyncMock(return_value=snapshot)
    monkeypatch.setattr(insights_router.service, "teacher_activity", AsyncMock())
    monkeypatch.setattr(insights_router.service, "monitoring_snapshot", checked)
    monkeypatch.setattr(insights_router.asyncio, "sleep", AsyncMock())
    monkeypatch.setattr(insights_router, "session_digest", lambda _: "demo-digest")
    session_active = AsyncMock(side_effect=[True, not revoked])
    monkeypatch.setattr(insights_router, "session_is_active", session_active)

    class Factory:
        def __call__(self):
            return self

        async def __aenter__(self):
            return SimpleNamespace()

        async def __aexit__(self, *_):
            return None

    monkeypatch.setattr(insights_router, "create_session_factory", Factory)
    request = SimpleNamespace(
        headers={}, is_disconnected=AsyncMock(side_effect=[False, False, True])
    )
    session = SimpleNamespace(rollback=AsyncMock())
    user = SimpleNamespace(id=teacher)

    async def scenario():
        response = await insights_router.stream(
            institution, activity, request, session, user
        )
        chunks = [chunk async for chunk in response.body_iterator]
        expected = 1 if revoked else 2
        assert sum(chunk.startswith("event: snapshot") for chunk in chunks) == expected
        assert checked.await_count == expected
        assert session_active.await_count == 2
        assert chunks[-1].startswith("event: closed")
        assert all("answers" not in chunk for chunk in chunks)
        session.rollback.assert_awaited_once()

    asyncio.run(scenario())


def test_insights_routes_require_supabase_identity():
    from fastapi.testclient import TestClient

    from app.core.database import get_session
    from app.main import app

    async def fake_session():
        yield MagicMock()

    institution, group, activity = [uuid.uuid4() for _ in range(3)]
    app.dependency_overrides[get_session] = fake_session
    try:
        with TestClient(app) as client:
            for path in (
                f"/api/v1/institutions/{institution}/analytics/groups/{group}",
                f"/api/v1/institutions/{institution}/monitoring/activities/{activity}",
                f"/api/v1/institutions/{institution}/coverage/groups/{group}/versions",
                f"/api/v1/institutions/{institution}/operations/usage",
            ):
                response = client.get(path)
                assert response.status_code == 401
    finally:
        app.dependency_overrides.pop(get_session, None)
