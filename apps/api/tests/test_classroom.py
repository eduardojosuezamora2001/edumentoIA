import asyncio
import uuid
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.academic import models as a
from app.academic import service as academic_service
from app.attendance import models as attendance_models
from app.attendance import schemas as attendance_schemas
from app.attendance import service as attendance_service
from app.classroom import models as m
from app.classroom import schemas as s
from app.classroom import service
from app.classroom.grading import attempt_questions, objective_grade, public_question
from app.classroom.policies import group_access
from app.classroom.routes import activities as classroom_router
from app.core.config import get_settings
from app.core.database import Base
from app.gradebook import models as gradebook_models
from app.gradebook import schemas as gradebook_schemas
from app.gradebook import service as gradebook_service
from app.identity_access.models import (
    DirectorAssignment,
    InstitutionMembership,
    InstitutionMembershipRole,
    Profile,
    Role,
    RolePermission,
    now_utc,
)
from app.reports import service as reports_service
from app.students import models as student_models
from app.students import schemas as student_schemas
from app.students import service as student_service
from app.tenancy.models import GoverningOrganization, Institution


def question_data(subject):
    return s.QuestionIn(
        kind="single",
        prompt="Choose A",
        options=[{"id": "A", "text": "A"}, {"id": "B", "text": "B"}],
        expected=["A"],
        points=Decimal(5),
        subject_id=subject,
        state="approved",
    )


def test_school_year_closure_requires_current_director(monkeypatch):
    actor, institution = uuid.uuid4(), uuid.uuid4()
    require_manager = AsyncMock()
    lock_configuration = AsyncMock()
    is_director = AsyncMock(return_value=False)
    monkeypatch.setattr(gradebook_service, "require_manager", require_manager)
    monkeypatch.setattr(gradebook_service, "lock_configuration", lock_configuration)
    monkeypatch.setattr(gradebook_service, "is_current_director", is_director)
    session = AsyncMock()

    with pytest.raises(HTTPException) as denied:
        asyncio.run(gradebook_service.require_closing_director(session, actor, institution))

    assert denied.value.status_code == 403
    require_manager.assert_awaited_once_with(session, actor, institution)
    is_director.assert_awaited_once_with(session, actor, institution)


def test_preview_checks_only_questions_in_the_authorized_activity(monkeypatch):
    institution, activity, group, student, question = (uuid.uuid4() for _ in range(5))
    content = question_data(uuid.uuid4()).model_dump(mode="json")
    manual = uuid.uuid4()
    matching = uuid.uuid4()
    snapshots = [
        {"id": str(question), "content": content, "points": "5.00"},
        {"id": str(manual), "content": {**content, "kind": "essay"}, "points": "5"},
        {
            "id": str(matching),
            "content": {
                "kind": "matching",
                "pairs": {"school": "noun", "study": "verb", "bright": "adjective"},
            },
            "points": "5",
        },
    ]
    access = AsyncMock()
    monkeypatch.setattr(classroom_router, "group_access", access)
    monkeypatch.setattr(
        service,
        "required",
        AsyncMock(
            return_value=SimpleNamespace(
                author_id=uuid.uuid4(), group_id=group, content={"snapshots": snapshots}
            )
        ),
    )
    session = AsyncMock()

    def check(question_id, answer):
        return asyncio.run(
            classroom_router.check_preview_answer(
                institution,
                activity,
                question_id,
                s.PreviewAnswerIn(answer=answer),
                session,
                SimpleNamespace(id=student),
            )
        )

    assert check(question, "A") == {"status": "correct"}
    assert check(question, "B") == {"status": "incorrect"}
    assert check(manual, "example") == {"status": "manual"}
    assert check(matching, {"school": "noun", "study": "adjective"}) == {
        "status": "incorrect",
        "pair_results": {"school": True, "study": False},
    }
    with pytest.raises(HTTPException) as missing:
        check(uuid.uuid4(), "A")
    assert missing.value.status_code == 404
    access.assert_awaited_with(session, student, institution, group, write=True)
    access.side_effect = HTTPException(403)
    with pytest.raises(HTTPException) as forbidden:
        check(question, "A")
    assert forbidden.value.status_code == 403


def test_no_solutions_in_student_question_and_exact_set_grading():
    content = question_data(uuid.uuid4()).model_dump(mode="json")
    public = public_question({"id": "question", "points": "5", "content": content})
    assert not {"expected", "pairs", "feedback"} & public.keys()
    assert objective_grade(content, "A", "5")["points"] == "5"
    assert objective_grade(content, "B", "5")["points"] == "0"
    content["kind"] = "multiple"
    assert objective_grade(content, ["A", "A"], "5")["points"] == "0"
    content["kind"] = "essay"
    assert objective_grade(content, "anything", "5")["points"] is None


def test_draft_preview_checks_only_one_question(monkeypatch):
    institution, assessment, group, actor, requested = [uuid.uuid4() for _ in range(5)]
    questions = [{"question_id": str(uuid.uuid4()), "points": "2"} for _ in range(59)]
    questions.append({"question_id": str(requested), "points": "5"})
    activity = SimpleNamespace(
        author_id=uuid.uuid4(), institution_id=institution, group_id=group, content={"questions": questions}
    )
    question = SimpleNamespace(
        content=question_data(uuid.uuid4()).model_dump(mode="json")
    )
    required = AsyncMock(side_effect=[activity, question])
    monkeypatch.setattr(service, "required", required)
    monkeypatch.setattr(classroom_router, "group_access", AsyncMock())
    session = AsyncMock()

    result = asyncio.run(
        classroom_router.check_preview_answer(
            institution,
            assessment,
            requested,
            s.PreviewAnswerIn(answer="A"),
            session,
            SimpleNamespace(id=actor),
        )
    )
    assert result == {"status": "correct"}
    assert required.await_count == 2
    required.assert_awaited_with(session, m.Question, institution, requested)
    session.scalars.assert_not_awaited()


def test_attempt_presentation_is_stable_and_keeps_answer_ids():
    content = question_data(uuid.uuid4()).model_dump(mode="json")
    snapshots = [
        {"id": str(uuid.uuid4()), "points": "5", "content": content} for _ in range(6)
    ]
    attempt_id = uuid.uuid4()
    first = attempt_questions(snapshots, attempt_id)
    assert first == attempt_questions(snapshots, attempt_id)
    assert {question["id"] for question in first} == {item["id"] for item in snapshots}
    assert all(
        {option["id"] for option in question["options"]} == {"A", "B"}
        for question in first
    )
    assert all("expected" not in question for question in first)


def test_attempt_groups_question_types_and_keeps_exam_order_within_each_type():
    single = question_data(uuid.uuid4()).model_dump(mode="json")
    binary = {
        **single,
        "options": [{"id": "yes", "text": "Yes"}, {"id": "no", "text": "No"}],
    }
    short = {**single, "kind": "short", "options": []}
    snapshots = [
        {"id": key, "points": "5", "content": content}
        for key, content in [
            ("s1", single),
            ("short", short),
            ("binary", binary),
            ("s2", single),
        ]
    ]
    attempt_id = uuid.uuid4()
    assert [q["id"] for q in attempt_questions(snapshots, attempt_id)] == [
        "s1",
        "s2",
        "binary",
        "short",
    ]
    quiz = attempt_questions(snapshots, attempt_id, shuffle_within_sections=True)
    assert {q["id"] for q in quiz[:2]} == {"s1", "s2"}
    assert [q["id"] for q in quiz[2:]] == ["binary", "short"]


def test_matching_keeps_teacher_order_in_preview_and_attempt():
    content = s.QuestionIn(
        kind="matching",
        prompt="Match the terms",
        points=5,
        subject_id=uuid.uuid4(),
        pairs={"A": "One", "B": "Two", "C": "Three"},
        matching_order={
            "categories": ["A", "B", "C"],
            "options": ["Three", "One", "Two"],
        },
    ).model_dump(mode="json")
    snapshot = {"id": "matching", "points": "5", "content": content}

    for question in (
        public_question(snapshot),
        attempt_questions([snapshot], uuid.uuid4())[0],
    ):
        assert question["left"] == ["A", "B", "C"]
        assert question["right"] == ["Three", "One", "Two"]
        assert not {"matching_order", "pairs", "expected"} & question.keys()

    content["matching_order"]["options"] = ["One", "One", "Three"]
    with pytest.raises(ValidationError, match="Matching order"):
        s.QuestionIn.model_validate(content)


def test_invalid_dates_scores_and_question_choices():
    with pytest.raises(ValidationError):
        s.QuestionIn(
            kind="single",
            prompt="Invalid",
            points=1,
            subject_id=uuid.uuid4(),
            options=[],
            expected=["secret"],
        )
    with pytest.raises(ValidationError):
        s.ActivityIn(
            title="Exam",
            kind="exam",
            opens_at=now_utc(),
            closes_at=now_utc() - timedelta(days=1),
            points=5,
        )


def test_attachment_signatures_and_size():
    from app.classroom.storage import detect_type

    assert detect_type(b"%PDF-1.7\n%%EOF") == "application/pdf"
    assert detect_type(b"\x89PNG\r\n\x1a\ncontent") == "image/png"
    for invalid in (b"<html>not a pdf</html>", b"%PDF-without-end"):
        with pytest.raises(HTTPException) as rejected:
            detect_type(invalid)
        assert rejected.value.status_code == 415
    with pytest.raises(HTTPException) as rejected:
        detect_type(b"x" * (10 * 1024 * 1024 + 1))
    assert rejected.value.status_code == 413


def test_storage_refuses_public_buckets(monkeypatch):
    from unittest.mock import AsyncMock

    import httpx

    from app.classroom import storage

    monkeypatch.setattr(
        storage,
        "storage_request",
        AsyncMock(return_value=httpx.Response(200, json={"public": True})),
    )
    with pytest.raises(HTTPException) as rejected:
        asyncio.run(storage.verify_bucket())
    assert rejected.value.status_code == 503


def test_student_cannot_upload_files_to_exams(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock

    from sqlalchemy.ext.asyncio import AsyncSession

    from app.classroom import storage

    session = MagicMock(spec=AsyncSession)
    activity = SimpleNamespace(
        group_id=uuid.uuid4(), status="published", content={"kind": "exam"}
    )
    monkeypatch.setattr(service, "required", AsyncMock(return_value=activity))
    monkeypatch.setattr(service, "group_access", AsyncMock(return_value=False))
    upload = AsyncMock()
    monkeypatch.setattr(storage, "upload", upload)
    with pytest.raises(HTTPException) as denied:
        asyncio.run(
            service.upload_attachment(
                session,
                uuid.uuid4(),
                uuid.uuid4(),
                uuid.uuid4(),
                "test.pdf",
                b"%PDF-1.7\n%%EOF",
            )
        )
    assert denied.value.status_code == 409
    upload.assert_not_awaited()


def test_supabase_classroom_attempt_lifecycle_and_isolation(monkeypatch):
    """All fixtures and DDL live in a random schema in a rolled-back transaction."""
    settings = get_settings()
    if not settings.database_url or settings.app_env not in ("local", "test"):
        pytest.skip("Requires authorized Supabase PostgreSQL test connection")

    async def scenario():
        engine = create_async_engine(settings.database_url)
        schema = "classroom_test_" + uuid.uuid4().hex
        try:
            async with engine.connect() as connection:
                transaction = await connection.begin()
                try:
                    await connection.execute(text(f'CREATE SCHEMA "{schema}"'))
                    scoped = await connection.execution_options(
                        schema_translate_map={None: schema}
                    )
                    classroom_tables = {
                        table.name
                        for table in Base.metadata.sorted_tables
                        if table.name
                        in {
                            "question_versions",
                            "classroom_activities",
                            "classroom_participants",
                            "activity_revisions",
                            "activity_submissions",
                            "assessment_attempts",
                            "classroom_attachments",
                            "question_generation_jobs",
                        }
                    }
                    await scoped.run_sync(
                        lambda sync: Base.metadata.create_all(
                            sync,
                            tables=[
                                table
                                for table in Base.metadata.sorted_tables
                                if table.schema is None
                                and table.name not in classroom_tables
                                and table.name
                                not in {
                                    "curriculum_documents",
                                    "curriculum_document_versions",
                                    "organization_academic_references",
                                    "catalog_classrooms",
                                    "institution_circuit_assignments",
                                    "mep_territorial_proposals",
                                    "document_processing_jobs",
                                    "document_chunks",
                                    "curriculum_adoptions",
                                    "rag_conversations",
                                    "rag_messages",
                                    "lesson_plans",
                                    "lesson_plan_revisions",
                                    "rag_daily_usage",
                                    "academic_curricula",
                                    "academic_curriculum_editions",
                                    "academic_curriculum_sources",
                                    "academic_curriculum_scopes",
                                    "academic_curriculum_assignments",
                                    "lesson_plan_applications",
                                    "grade_schemes",
                                    "grade_categories",
                                    "grade_items",
                                    "grade_entries",
                                    "grade_revisions",
                                    "gradebook_closures",
                                    "grade_rectifications",
                                    "student_record_revisions",
                                    "exam_monitoring_events",
                                    "exam_incident_reviews",
                                    "curriculum_coverage_links",
                                    "educational_recommendation_jobs",
                                }
                            ],
                        )
                    )
                    await connection.execute(
                        text(f'SET LOCAL search_path TO "{schema}", pg_catalog')
                    )

                    def migrate(sync):
                        import importlib.util
                        from pathlib import Path

                        from alembic.migration import MigrationContext
                        from alembic.operations import Operations

                        path = (
                            Path(__file__).resolve().parents[1]
                            / "alembic/versions/080235effdd6_classroom_assessments.py"
                        )
                        spec = importlib.util.spec_from_file_location(
                            "classroom_migration", path
                        )
                        module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(module)
                        with Operations.context(MigrationContext.configure(sync)):
                            module.upgrade()

                    await scoped.run_sync(migrate)
                    protected = (
                        await connection.execute(
                            text(
                                "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname=:schema AND c.relrowsecurity"
                            ),
                            {"schema": schema},
                        )
                    ).scalar()
                    assert protected == 7

                    def migrate_gradebook(sync):
                        import importlib.util
                        from pathlib import Path

                        from alembic.migration import MigrationContext
                        from alembic.operations import Operations

                        path = (
                            Path(__file__).resolve().parents[1]
                            / "alembic/versions/b7b5c70c683a_gradebook_academic_closures.py"
                        )
                        spec = importlib.util.spec_from_file_location(
                            "gradebook_migration", path
                        )
                        module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(module)
                        with Operations.context(MigrationContext.configure(sync)):
                            module.upgrade()

                    await scoped.run_sync(migrate_gradebook)
                    gradebook_protected = (
                        await connection.execute(
                            text(
                                "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname=:schema AND c.relrowsecurity"
                            ),
                            {"schema": schema},
                        )
                    ).scalar()
                    assert gradebook_protected == 14

                    def migrate_student_revisions(sync):
                        import importlib.util
                        from pathlib import Path

                        from alembic.migration import MigrationContext
                        from alembic.operations import Operations

                        path = (
                            Path(__file__).resolve().parents[1]
                            / "alembic/versions/4d0a8ee09a21_student_record_revisions.py"
                        )
                        spec = importlib.util.spec_from_file_location(
                            "student_revision_migration", path
                        )
                        module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(module)
                        with Operations.context(MigrationContext.configure(sync)):
                            module.upgrade()

                    await scoped.run_sync(migrate_student_revisions)
                    revision_protected = (
                        await connection.execute(
                            text(
                                "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname=:schema AND c.relrowsecurity"
                            ),
                            {"schema": schema},
                        )
                    ).scalar()
                    assert revision_protected == 15
                    factory = async_sessionmaker(
                        scoped,
                        expire_on_commit=False,
                        join_transaction_mode="create_savepoint",
                    )
                    (
                        teacher,
                        student,
                        outsider,
                        reviewer,
                        guardian,
                        student2,
                        teacher_only,
                    ) = [uuid.uuid4() for _ in range(7)]
                    institution_id, group_id, subject_id = [
                        uuid.uuid4() for _ in range(3)
                    ]
                    async with factory.begin() as session:
                        for user in (
                            teacher,
                            student,
                            outsider,
                            reviewer,
                            guardian,
                            student2,
                            teacher_only,
                        ):
                            session.add(Profile(id=user, email=f"{user}@example.test"))
                        await session.flush()
                        org = GoverningOrganization(
                            name="DEMO testing only",
                            organization_type="OTHER",
                            evidence_ref="synthetic",
                            status="active",
                        )
                        session.add(org)
                        await session.flush()
                        session.add(
                            Institution(
                                id=institution_id,
                                name="Testing",
                                governing_organization_id=org.id,
                                institution_type="test",
                                creation_key=uuid.uuid4(),
                                created_by=teacher,
                                status="active",
                            )
                        )
                        await session.flush()
                        teacher_member = InstitutionMembership(
                            institution_id=institution_id, user_id=teacher
                        )
                        student_member = InstitutionMembership(
                            institution_id=institution_id, user_id=student
                        )
                        reviewer_member = InstitutionMembership(
                            institution_id=institution_id, user_id=reviewer
                        )
                        guardian_member = InstitutionMembership(
                            institution_id=institution_id, user_id=guardian
                        )
                        student2_member = InstitutionMembership(
                            institution_id=institution_id, user_id=student2
                        )
                        teacher_only_member = InstitutionMembership(
                            institution_id=institution_id, user_id=teacher_only
                        )
                        teacher_role = Role(name="teacher", scope_type="institution")
                        reviewer_role = Role(
                            name="attendance_reviewer", scope_type="institution"
                        )
                        reviewer_admin_role = Role(
                            name="administrator", scope_type="institution"
                        )
                        guardian_role = Role(name="guardian", scope_type="institution")
                        teacher_only_role = Role(
                            name="teaching_staff_test", scope_type="institution"
                        )
                        student_role = await session.scalar(
                            select(Role).where(
                                Role.name == "student", Role.scope_type == "institution"
                            )
                        )
                        assert student_role is not None
                        session.add_all(
                            [
                                teacher_member,
                                student_member,
                                reviewer_member,
                                teacher_role,
                                reviewer_role,
                                reviewer_admin_role,
                                guardian_member,
                                guardian_role,
                                student2_member,
                                teacher_only_member,
                                teacher_only_role,
                            ]
                        )
                        await session.flush()
                        session.add_all(
                            [
                                InstitutionMembershipRole(
                                    membership_id=teacher_member.id,
                                    role_id=teacher_role.id,
                                ),
                                InstitutionMembershipRole(
                                    membership_id=student_member.id,
                                    role_id=student_role.id,
                                ),
                                InstitutionMembershipRole(
                                    membership_id=reviewer_member.id,
                                    role_id=reviewer_role.id,
                                ),
                                InstitutionMembershipRole(
                                    membership_id=reviewer_member.id,
                                    role_id=reviewer_admin_role.id,
                                ),
                                InstitutionMembershipRole(
                                    membership_id=guardian_member.id,
                                    role_id=guardian_role.id,
                                ),
                                InstitutionMembershipRole(
                                    membership_id=student2_member.id,
                                    role_id=student_role.id,
                                ),
                                InstitutionMembershipRole(
                                    membership_id=teacher_only_member.id,
                                    role_id=teacher_only_role.id,
                                ),
                                RolePermission(
                                    role_id=teacher_role.id,
                                    permission="classroom:teach",
                                ),
                                RolePermission(
                                    role_id=teacher_role.id,
                                    permission="academic:manage",
                                ),
                                RolePermission(
                                    role_id=reviewer_role.id,
                                    permission="academic:manage",
                                ),
                                RolePermission(
                                    role_id=guardian_role.id,
                                    permission="students:read_linked",
                                ),
                                RolePermission(
                                    role_id=teacher_only_role.id,
                                    permission="classroom:teach",
                                ),
                            ]
                        )
                        campus = a.Campus(
                            institution_id=institution_id, code="T", name="Test"
                        )
                        program = a.Program(
                            institution_id=institution_id,
                            code="T",
                            name="Test",
                            kind="independent",
                            modality="test",
                            duration_unit="hour",
                            duration_value=1,
                        )
                        session.add_all(
                            [
                                campus,
                                program,
                                a.Subject(
                                    id=subject_id,
                                    institution_id=institution_id,
                                    code="T",
                                    name="Test",
                                ),
                            ]
                        )
                        await session.flush()
                        level = a.Level(
                            institution_id=institution_id,
                            program_id=program.id,
                            position=1,
                            name="Test",
                        )
                        session.add(level)
                        await session.flush()
                        link = a.ProgramSubject(
                            institution_id=institution_id,
                            program_id=program.id,
                            level_id=level.id,
                            subject_id=subject_id,
                        )
                        period = a.Period(
                            institution_id=institution_id,
                            program_id=program.id,
                            name="Test",
                            starts_on=now_utc().date(),
                            ends_on=(now_utc() + timedelta(days=2)).date(),
                            status="active",
                        )
                        session.add_all([link, period])
                        await session.flush()
                        offering = a.Offering(
                            institution_id=institution_id,
                            program_id=program.id,
                            program_subject_id=link.id,
                            period_id=period.id,
                            status="active",
                        )
                        session.add(offering)
                        await session.flush()
                        session.add(
                            a.Group(
                                id=group_id,
                                institution_id=institution_id,
                                offering_id=offering.id,
                                campus_id=campus.id,
                                code="T",
                                capacity=10,
                                status="active",
                            )
                        )
                        await session.flush()
                        student_identity = student_models.Student()
                        session.add(student_identity)
                        await session.flush()
                        student_record = student_models.StudentInstitutionRecord(
                            institution_id=institution_id,
                            student_id=student_identity.id,
                            linked_user_id=student,
                            display_name="Test Student",
                        )
                        session.add(student_record)
                        await session.flush()
                        student_enrollment = student_models.Enrollment(
                            institution_id=institution_id,
                            record_id=student_record.id,
                            group_id=group_id,
                        )
                        session.add(student_enrollment)
                        session.add_all(
                            [
                                a.TeachingAssignment(
                                    institution_id=institution_id,
                                    group_id=group_id,
                                    membership_id=teacher_member.id,
                                    assigned_by=teacher,
                                ),
                                a.TeachingAssignment(
                                    institution_id=institution_id,
                                    group_id=group_id,
                                    membership_id=teacher_only_member.id,
                                    assigned_by=teacher,
                                ),
                                m.Participant(
                                    institution_id=institution_id,
                                    group_id=group_id,
                                    membership_id=student_member.id,
                                ),
                            ]
                        )
                    async with factory.begin() as session:
                        second_group = a.Group(
                            institution_id=institution_id,
                            offering_id=offering.id,
                            campus_id=campus.id,
                            code="CAPACITY",
                            capacity=1,
                            status="active",
                        )
                        session.add(second_group)
                        await session.flush()
                        second_group_id = second_group.id
                    with pytest.raises(HTTPException) as other_teacher_group:
                        async with factory() as session:
                            await attendance_service.staff_group_access(
                                session,
                                teacher_only,
                                institution_id,
                                second_group_id,
                                write=True,
                            )
                    assert other_teacher_group.value.status_code == 403
                    with pytest.raises(HTTPException) as unenrolled:
                        async with factory() as session:
                            await service.participant(
                                session,
                                teacher,
                                institution_id,
                                second_group_id,
                                s.ParticipantIn(membership_id=student_member.id),
                            )
                    assert unenrolled.value.status_code == 422
                    async with factory.begin() as session:
                        current = await session.scalar(
                            select(student_models.Enrollment).where(
                                student_models.Enrollment.record_id
                                == student_record.id,
                                student_models.Enrollment.group_id == group_id,
                            )
                        )
                        assert current is not None
                        current.status = "withdrawn"
                        await session.flush()
                        with pytest.raises(HTTPException) as inactive:
                            await group_access(
                                session, student, institution_id, group_id
                            )
                        assert inactive.value.status_code == 403
                        current.status = "active"
                    with pytest.raises(HTTPException) as denied:
                        async with factory() as session:
                            await student_service.create_student(
                                session,
                                outsider,
                                institution_id,
                                student_schemas.StudentIn(display_name="Unauthorized"),
                            )
                    assert denied.value.status_code == 403
                    async with factory() as session:
                        first_record = await student_service.create_student(
                            session,
                            teacher,
                            institution_id,
                            student_schemas.StudentIn(display_name="No Account A"),
                        )
                    async with factory() as session:
                        second_record = await student_service.create_student(
                            session,
                            teacher,
                            institution_id,
                            student_schemas.StudentIn(display_name="No Account B"),
                        )
                    async with factory() as session:
                        first_enrollment = await student_service.enroll(
                            session,
                            teacher,
                            institution_id,
                            first_record.id,
                            student_schemas.EnrollmentIn(group_id=second_group_id),
                        )
                    with pytest.raises(HTTPException) as duplicate_account:
                        async with factory() as session:
                            await student_service.update_student(
                                session,
                                reviewer,
                                institution_id,
                                first_record.id,
                                student_schemas.StudentUpdate(
                                    linked_user_id=student,
                                    reason="Verified account link request",
                                ),
                            )
                    assert duplicate_account.value.status_code == 409
                    async with factory() as session:
                        linked_record = await student_service.update_student(
                            session,
                            reviewer,
                            institution_id,
                            first_record.id,
                            student_schemas.StudentUpdate(
                                linked_user_id=student2,
                                reason="Verified student account ownership",
                            ),
                        )
                    assert linked_record.linked_user_id == student2
                    async with factory() as session:
                        assert not await group_access(
                            session, student2, institution_id, second_group_id
                        )
                    with pytest.raises(HTTPException) as duplicate:
                        async with factory() as session:
                            await student_service.enroll(
                                session,
                                teacher,
                                institution_id,
                                first_record.id,
                                student_schemas.EnrollmentIn(group_id=second_group_id),
                            )
                    assert duplicate.value.status_code == 409
                    with pytest.raises(HTTPException) as full:
                        async with factory() as session:
                            await student_service.enroll(
                                session,
                                teacher,
                                institution_id,
                                second_record.id,
                                student_schemas.EnrollmentIn(group_id=second_group_id),
                            )
                    assert full.value.status_code == 409
                    async with factory() as session:
                        withdrawn = await student_service.withdraw(
                            session, teacher, institution_id, first_enrollment.id
                        )
                    assert withdrawn.status == "withdrawn"
                    async with factory() as session:
                        participant = await session.scalar(
                            select(m.Participant).where(
                                m.Participant.group_id == second_group_id,
                                m.Participant.membership_id == student2_member.id,
                            )
                        )
                        assert participant.status == "revoked"
                    async with factory() as session:
                        inactive_record = await student_service.update_student(
                            session,
                            reviewer,
                            institution_id,
                            first_record.id,
                            student_schemas.StudentUpdate(
                                display_name="Student A archived",
                                status="inactive",
                                reason="Institution reviewed inactive registration",
                            ),
                        )
                    assert inactive_record.status == "inactive"
                    async with factory() as session:
                        revisions = (
                            await session.scalars(
                                select(student_models.StudentRecordRevision).where(
                                    student_models.StudentRecordRevision.record_id
                                    == first_record.id
                                )
                            )
                        ).all()
                        assert len(revisions) == 2
                    async with factory() as session:
                        replacement = await student_service.enroll(
                            session,
                            teacher,
                            institution_id,
                            second_record.id,
                            student_schemas.EnrollmentIn(group_id=second_group_id),
                        )
                    assert replacement.status == "active"
                    with pytest.raises(HTTPException) as outside_period:
                        async with factory() as session:
                            await attendance_service.create_class_session(
                                session,
                                teacher,
                                institution_id,
                                group_id,
                                attendance_schemas.ClassSessionIn(
                                    occurs_on=(now_utc() + timedelta(days=10)).date(),
                                    label="Lesson 1",
                                ),
                            )
                    assert outside_period.value.status_code == 422
                    local_date = now_utc().date()
                    next_utc_day = local_date + timedelta(days=1)
                    with monkeypatch.context() as clock:
                        clock.setattr(
                            attendance_service,
                            "now_utc",
                            lambda: datetime.combine(next_utc_day, time(2), tzinfo=UTC),
                        )
                        async with factory() as session:
                            class_session = (
                                await attendance_service.create_class_session(
                                    session,
                                    teacher,
                                    institution_id,
                                    group_id,
                                    attendance_schemas.ClassSessionIn(),
                                )
                            )
                    assert class_session.occurs_on == local_date
                    assert class_session.label == ""
                    with pytest.raises(HTTPException) as denied_attendance:
                        async with factory() as session:
                            await attendance_service.record_attendance(
                                session,
                                outsider,
                                institution_id,
                                class_session.id,
                                attendance_schemas.AttendanceIn(
                                    enrollment_id=student_enrollment.id,
                                    status="absent",
                                ),
                            )
                    assert denied_attendance.value.status_code == 403
                    async with factory() as session:
                        entry = await attendance_service.record_attendance(
                            session,
                            teacher,
                            institution_id,
                            class_session.id,
                            attendance_schemas.AttendanceIn(
                                enrollment_id=student_enrollment.id, status="absent"
                            ),
                        )
                    with pytest.raises(HTTPException) as duplicate_attendance:
                        async with factory() as session:
                            await attendance_service.record_attendance(
                                session,
                                teacher,
                                institution_id,
                                class_session.id,
                                attendance_schemas.AttendanceIn(
                                    enrollment_id=student_enrollment.id,
                                    status="present",
                                ),
                            )
                    assert duplicate_attendance.value.status_code == 409
                    with pytest.raises(HTTPException) as other_group:
                        async with factory() as session:
                            await attendance_service.record_attendance(
                                session,
                                teacher,
                                institution_id,
                                class_session.id,
                                attendance_schemas.AttendanceIn(
                                    enrollment_id=replacement.id, status="present"
                                ),
                            )
                    assert other_group.value.status_code == 422
                    async with factory() as session:
                        corrected = await attendance_service.correct_attendance(
                            session,
                            teacher,
                            institution_id,
                            entry.id,
                            attendance_schemas.AttendanceCorrectionIn(
                                status="late",
                                observation="Arrived after start",
                                reason="Teacher verified the arrival time",
                            ),
                        )
                    assert corrected.status == "late"
                    async with factory() as session:
                        revisions = (
                            await session.scalars(
                                select(attendance_models.AttendanceRevision).where(
                                    attendance_models.AttendanceRevision.entry_id
                                    == entry.id
                                )
                            )
                        ).all()
                        assert len(revisions) == 1
                        assert revisions[0].old_status == "absent"
                        assert revisions[0].new_status == "late"
                        summary = await attendance_service.group_summary(
                            session, teacher, institution_id, group_id
                        )
                        assert (summary.sessions, summary.late) == (1, 1)
                    with pytest.raises(HTTPException) as learner_report:
                        async with factory() as session:
                            await attendance_service.group_summary(
                                session, student, institution_id, group_id
                            )
                    assert learner_report.value.status_code == 403
                    async with factory() as session:
                        await attendance_service.submit_justification(
                            session,
                            teacher,
                            institution_id,
                            entry.id,
                            attendance_schemas.JustificationIn(
                                reason="Document reviewed by staff"
                            ),
                        )
                    with pytest.raises(HTTPException) as self_approval:
                        async with factory() as session:
                            await attendance_service.decide_justification(
                                session,
                                teacher,
                                institution_id,
                                entry.id,
                                attendance_schemas.JustificationDecisionIn(
                                    status="accepted", reason="Evidence accepted"
                                ),
                            )
                    assert self_approval.value.status_code == 403
                    async with factory() as session:
                        decided = await attendance_service.decide_justification(
                            session,
                            reviewer,
                            institution_id,
                            entry.id,
                            attendance_schemas.JustificationDecisionIn(
                                status="accepted", reason="Evidence accepted"
                            ),
                        )
                    assert decided.status == "accepted"
                    async with factory() as session:
                        summary = await attendance_service.group_summary(
                            session, teacher, institution_id, group_id
                        )
                        assert summary.justified == 1
                    with pytest.raises(HTTPException) as unverified_guardian:
                        async with factory() as session:
                            await student_service.link_guardian(
                                session,
                                reviewer,
                                institution_id,
                                student_record.id,
                                student_schemas.GuardianLinkIn(
                                    guardian_user_id=outsider,
                                    relationship_type="legal guardian",
                                    evidence_ref="test-evidence",
                                ),
                            )
                    assert unverified_guardian.value.status_code == 422
                    async with factory() as session:
                        guardian_link = await student_service.link_guardian(
                            session,
                            reviewer,
                            institution_id,
                            student_record.id,
                            student_schemas.GuardianLinkIn(
                                guardian_user_id=guardian,
                                relationship_type="legal guardian",
                                evidence_ref="test-evidence",
                                can_view_attendance=True,
                            ),
                        )
                    async with factory() as session:
                        allowed = await student_service.require_guardian_link(
                            session,
                            guardian,
                            institution_id,
                            student_record.id,
                            attendance=True,
                        )
                        assert allowed.id == guardian_link.id
                        with pytest.raises(HTTPException) as no_grades:
                            await student_service.require_guardian_link(
                                session,
                                guardian,
                                institution_id,
                                student_record.id,
                                grades=True,
                            )
                        assert no_grades.value.status_code == 403
                    from unittest.mock import AsyncMock

                    from app.classroom import storage

                    audio_id = uuid.uuid4()
                    version = question_data(subject_id)
                    version.media = [
                        s.QuestionMedia(
                            id=audio_id, kind="audio", label="Listening", play_limit=3
                        )
                    ]
                    monkeypatch.setattr(
                        storage,
                        "signed_url",
                        AsyncMock(return_value="https://example.test/audio"),
                    )
                    async with factory() as session:
                        q = await service.question(
                            session,
                            teacher,
                            institution_id,
                            group_id,
                            version,
                        )
                    content = s.ActivityIn(
                        title="Test exam",
                        kind="exam",
                        opens_at=now_utc() - timedelta(minutes=1),
                        closes_at=now_utc() + timedelta(hours=1),
                        points=Decimal(5),
                        questions=[
                            s.AssessmentItem(question_id=q.id, points=Decimal(5))
                        ],
                    )
                    async with factory() as session:
                        activity = await service.create_activity(
                            session,
                            teacher,
                            institution_id,
                            group_id,
                            content,
                            publish_now=True,
                        )
                        assert activity.status == "published"
                    reuse = s.ReuseActivity(group_ids=[second_group_id])
                    with pytest.raises(HTTPException) as forbidden_reuse:
                        async with factory() as session:
                            await service.reuse_activity(
                                session,
                                teacher_only,
                                institution_id,
                                activity.id,
                                reuse,
                            )
                    assert forbidden_reuse.value.status_code == 404
                    async with factory.begin() as session:
                        session.add(
                            a.TeachingAssignment(
                                institution_id=institution_id,
                                group_id=second_group_id,
                                membership_id=teacher_member.id,
                                assigned_by=teacher,
                            )
                        )
                    async with factory() as session:
                        [copy] = await service.reuse_activity(
                            session, teacher, institution_id, activity.id, reuse
                        )
                        assert copy.id != activity.id
                        assert copy.group_id == second_group_id
                        assert copy.status == "draft"
                        assert (
                            copy.content["questions"] == activity.content["questions"]
                        )
                        assert "snapshots" not in copy.content
                    async with factory() as session:
                        [retried] = await service.reuse_activity(
                            session, teacher, institution_id, activity.id, reuse
                        )
                        assert retried.id == copy.id
                    async with factory() as session:
                        scheme = await gradebook_service.create_scheme(
                            session,
                            teacher,
                            institution_id,
                            gradebook_schemas.SchemeIn(
                                offering_id=offering.id, name="Local scheme"
                            ),
                        )
                    with pytest.raises(HTTPException) as unconfigured:
                        async with factory() as session:
                            await gradebook_service.activate_scheme(
                                session, teacher, institution_id, scheme.id
                            )
                    assert unconfigured.value.status_code == 422
                    async with factory() as session:
                        category = await gradebook_service.add_category(
                            session,
                            teacher,
                            institution_id,
                            scheme.id,
                            gradebook_schemas.CategoryIn(
                                name="Assessments", weight=Decimal(100)
                            ),
                        )
                    async with factory() as session:
                        activated = await gradebook_service.activate_scheme(
                            session, teacher, institution_id, scheme.id
                        )
                    assert activated.status == "active"
                    async with factory() as session:
                        grade_item = await gradebook_service.create_item(
                            session,
                            teacher,
                            institution_id,
                            group_id,
                            gradebook_schemas.ItemIn(
                                activity_id=activity.id, category_id=category.id
                            ),
                        )
                    async with factory() as session:
                        with pytest.raises(HTTPException) as denied:
                            await service.start(
                                session, outsider, institution_id, activity.id
                            )
                        assert denied.value.status_code == 403
                    async with factory() as session:
                        first = await service.start(
                            session, student, institution_id, activity.id
                        )
                    for expected in (2, 1, 0):
                        async with factory() as session:
                            authorization = await service.authorize_attempt_media(
                                session,
                                student,
                                institution_id,
                                first["id"],
                                q.id,
                                audio_id,
                            )
                            assert authorization["remaining"] == expected
                    async with factory() as session:
                        status = await service.authorize_attempt_media(
                            session,
                            student,
                            institution_id,
                            first["id"],
                            q.id,
                            audio_id,
                            status_only=True,
                        )
                        assert status == {"remaining": 0}
                    with pytest.raises(HTTPException) as exhausted:
                        async with factory() as session:
                            await service.authorize_attempt_media(
                                session,
                                student,
                                institution_id,
                                first["id"],
                                q.id,
                                audio_id,
                            )
                    assert exhausted.value.status_code == 409
                    async with factory() as session:
                        recovered = await service.start(
                            session, student, institution_id, activity.id
                        )
                    assert (
                        first["id"] == recovered["id"]
                        and first["expires_at"] == recovered["expires_at"]
                    )
                    async with factory() as session:
                        saved = await service.save(
                            session,
                            student,
                            institution_id,
                            first["id"],
                            s.AnswersIn(revision=0, answers={str(q.id): "A"}),
                        )
                    async with factory() as session:
                        with pytest.raises(HTTPException) as conflict:
                            await service.save(
                                session,
                                student,
                                institution_id,
                                first["id"],
                                s.AnswersIn(revision=0, answers={str(q.id): "B"}),
                            )
                        assert conflict.value.status_code == 409
                    async with factory() as session:
                        result = await service.save(
                            session,
                            student,
                            institution_id,
                            first["id"],
                            s.AnswersIn(
                                revision=saved["revision"], answers={str(q.id): "A"}
                            ),
                            submit=True,
                        )
                    assert result["status"] == "graded" and result["grades"] is None
                    async with factory() as session:
                        released = await service.release(
                            session, teacher, institution_id, first["id"]
                        )
                    assert released["grades"][str(q.id)]["points"] == "5"
                    async with factory() as session:
                        imported_grade = await gradebook_service.record_grade(
                            session,
                            teacher,
                            institution_id,
                            grade_item.id,
                            gradebook_schemas.GradeIn(
                                enrollment_id=student_enrollment.id,
                                attempt_id=first["id"],
                            ),
                        )
                    assert imported_grade.points == Decimal(5)
                    assert imported_grade.source == "assessment"
                    with pytest.raises(HTTPException) as missing_reason:
                        async with factory() as session:
                            await gradebook_service.record_grade(
                                session,
                                teacher,
                                institution_id,
                                grade_item.id,
                                gradebook_schemas.GradeIn(
                                    enrollment_id=student_enrollment.id,
                                    points=Decimal(4),
                                ),
                            )
                    assert missing_reason.value.status_code == 422
                    async with factory() as session:
                        corrected_grade = await gradebook_service.record_grade(
                            session,
                            teacher,
                            institution_id,
                            grade_item.id,
                            gradebook_schemas.GradeIn(
                                enrollment_id=student_enrollment.id,
                                points=Decimal(4),
                                reason="Teacher reviewed manual evidence",
                            ),
                        )
                    assert corrected_grade.points == Decimal(4)
                    async with factory() as session:
                        published_grade = await gradebook_service.publish_grade(
                            session, teacher, institution_id, corrected_grade.id
                        )
                    assert published_grade.status == "published"
                    async with factory() as session:
                        outcome = await gradebook_service.group_result(
                            session,
                            teacher,
                            institution_id,
                            group_id,
                            student_enrollment.id,
                        )
                        assert outcome.complete
                        assert outcome.result_percent == Decimal(80)
                    async with factory() as session:
                        with pytest.raises(HTTPException):
                            await service.read_attempt(
                                session, student, uuid.uuid4(), first["id"]
                            )
                    # Immutable snapshots survive later question versions.
                    revised = question_data(subject_id)
                    revised.expected = ["B"]
                    async with factory() as session:
                        newer = await service.question(
                            session,
                            teacher,
                            institution_id,
                            group_id,
                            revised,
                            previous=q.id,
                        )
                    assert newer.version == 2
                    async with factory() as session:
                        frozen = await session.get(m.Activity, activity.id)
                        assert frozen.content["snapshots"][0]["content"][
                            "expected"
                        ] == ["A"]
                        attempt = await session.get(m.Attempt, first["id"])
                        attempt.status = "in_progress"
                        attempt.expires_at = now_utc() - timedelta(seconds=1)
                        await session.commit()
                    async with factory() as session:
                        expired = await service.save(
                            session,
                            student,
                            institution_id,
                            first["id"],
                            s.AnswersIn(revision=0, answers={str(q.id): "B"}),
                        )
                    assert (
                        expired["status"] != "in_progress"
                        and expired["answers"][str(q.id)] == "A"
                    )
                    # Open answers require an authorized human correction.
                    essay_data = question_data(subject_id)
                    essay_data.kind = "essay"
                    essay_data.options = []
                    essay_data.expected = []
                    async with factory() as session:
                        essay = await service.question(
                            session, teacher, institution_id, group_id, essay_data
                        )
                    essay_activity = content.model_copy(
                        update={
                            "questions": [
                                s.AssessmentItem(
                                    question_id=essay.id, points=Decimal(5)
                                )
                            ]
                        }
                    )
                    async with factory() as session:
                        assignment = await service.create_activity(
                            session, teacher, institution_id, group_id, essay_activity
                        )
                    async with factory() as session:
                        await service.publish(
                            session, teacher, institution_id, assignment.id
                        )
                    async with factory() as session:
                        draft = await service.start(
                            session, student, institution_id, assignment.id
                        )
                    async with factory() as session:
                        submitted = await service.save(
                            session,
                            student,
                            institution_id,
                            draft["id"],
                            s.AnswersIn(
                                revision=0, answers={str(essay.id): "A written answer"}
                            ),
                            submit=True,
                        )
                    assert submitted["status"] == "submitted"
                    async with factory() as session:
                        with pytest.raises(HTTPException) as denied:
                            await service.grade(
                                session,
                                student,
                                institution_id,
                                draft["id"],
                                s.GradeIn(
                                    revision=submitted["revision"],
                                    question_id=essay.id,
                                    points=Decimal(5),
                                    feedback="Self grading",
                                ),
                            )
                        assert denied.value.status_code == 403
                    async with factory() as session:
                        graded = await service.grade(
                            session,
                            teacher,
                            institution_id,
                            draft["id"],
                            s.GradeIn(
                                revision=submitted["revision"],
                                question_id=essay.id,
                                points=Decimal(4),
                                feedback="Reviewed by teacher",
                            ),
                        )
                    assert graded["status"] == "graded"
                    async with factory() as session:
                        closed_group = await gradebook_service.close_group(
                            session, teacher, institution_id, group_id
                        )
                    assert closed_group.group_id == group_id
                    with pytest.raises(HTTPException) as ordinary_edit:
                        async with factory() as session:
                            await gradebook_service.record_grade(
                                session,
                                teacher,
                                institution_id,
                                grade_item.id,
                                gradebook_schemas.GradeIn(
                                    enrollment_id=student_enrollment.id,
                                    points=Decimal(5),
                                    reason="Ordinary edit after closure",
                                ),
                            )
                    assert ordinary_edit.value.status_code == 409
                    with pytest.raises(HTTPException) as non_director:
                        async with factory() as session:
                            await gradebook_service.close_school_year(
                                session, teacher, institution_id, period.starts_on.year
                            )
                    assert non_director.value.status_code == 403
                    async with factory.begin() as session:
                        session.add(
                            DirectorAssignment(
                                institution_id=institution_id,
                                membership_id=teacher_member.id,
                                appointed_by=teacher,
                            )
                        )
                    with pytest.raises(HTTPException) as incomplete_period:
                        async with factory() as session:
                            await gradebook_service.close_school_year(
                                session, teacher, institution_id, period.starts_on.year
                            )
                    assert incomplete_period.value.status_code == 409
                    async with factory() as session:
                        rectification = await gradebook_service.request_rectification(
                            session,
                            teacher,
                            institution_id,
                            published_grade.id,
                            gradebook_schemas.RectificationIn(
                                proposed_points=Decimal(5),
                                reason="Evidence reviewed after closure",
                            ),
                        )
                    with pytest.raises(HTTPException) as self_rectification:
                        async with factory() as session:
                            await gradebook_service.decide_rectification(
                                session,
                                teacher,
                                institution_id,
                                rectification.id,
                                True,
                            )
                    assert self_rectification.value.status_code == 403
                    async with factory() as session:
                        approved = await gradebook_service.decide_rectification(
                            session,
                            reviewer,
                            institution_id,
                            rectification.id,
                            True,
                        )
                    assert approved.status == "approved"
                    async with factory() as session:
                        executed = await gradebook_service.execute_rectification(
                            session, reviewer, institution_id, rectification.id
                        )
                    assert executed.status == "executed"
                    async with factory() as session:
                        revised_result = await gradebook_service.group_result(
                            session,
                            teacher,
                            institution_id,
                            group_id,
                            student_enrollment.id,
                        )
                        assert revised_result.closed
                        assert revised_result.result_percent == Decimal(100)
                        revisions = (
                            await session.scalars(
                                select(gradebook_models.GradeRevision).where(
                                    gradebook_models.GradeRevision.entry_id
                                    == published_grade.id
                                )
                            )
                        ).all()
                        assert len(revisions) == 3
                        history = await reports_service.student_history(
                            session,
                            teacher,
                            institution_id,
                            student_record.id,
                        )
                        assert len(history.enrollments) == 1
                        assert history.enrollments[0].result_percent == Decimal(100)
                        assert history.enrollments[0].attendance.late == 1
                        report = await reports_service.group_report(
                            session, teacher, institution_id, group_id
                        )
                        assert report.closed and report.complete_enrollments == 1
                        period_report = await reports_service.period_report(
                            session, teacher, institution_id, period.id
                        )
                        assert len(period_report.groups) == 2
                        filtered_report = await reports_service.period_report(
                            session,
                            teacher,
                            institution_id,
                            period.id,
                            program_id=program.id,
                            level_id=level.id,
                            group_id=group_id,
                        )
                        assert [item.group_id for item in filtered_report.groups] == [
                            group_id
                        ]
                        with pytest.raises(HTTPException) as wrong_program:
                            await reports_service.period_report(
                                session,
                                teacher,
                                institution_id,
                                period.id,
                                program_id=uuid.uuid4(),
                            )
                        assert wrong_program.value.status_code == 422
                    with pytest.raises(HTTPException) as outsider_history:
                        async with factory() as session:
                            await reports_service.student_history(
                                session,
                                outsider,
                                institution_id,
                                student_record.id,
                            )
                    assert outsider_history.value.status_code == 403
                    # Verify HTTP contracts using the real router and database.
                    import httpx

                    from app.core.database import get_session
                    from app.identity_access.auth import CurrentUser, current_user
                    from app.main import app

                    async def override_session():
                        async with factory() as test_session:
                            yield test_session

                    app.dependency_overrides[get_session] = override_session
                    app.dependency_overrides[current_user] = lambda: CurrentUser(
                        student, "student@example.test"
                    )
                    try:
                        async with httpx.AsyncClient(
                            transport=httpx.ASGITransport(app=app),
                            base_url="http://test",
                        ) as client:
                            response = await client.get(
                                f"/api/v1/institutions/{institution_id}/attempts/{draft['id']}"
                            )
                            assert response.status_code == 200
                            assert response.json()["grades"] is None
                            assert "expected" not in str(response.json()["questions"])
                            denied = await client.get(
                                f"/api/v1/institutions/{institution_id}/classrooms/{group_id}/questions"
                            )
                            assert denied.status_code == 403
                            denied = await client.post(
                                f"/api/v1/institutions/{institution_id}/activities/{assignment.id}/publish"
                            )
                            assert denied.status_code == 403
                            denied = await client.get(
                                f"/api/v1/institutions/{institution_id}/groups/{group_id}/roster"
                            )
                            assert denied.status_code == 403
                            own_grades = await client.get(
                                f"/api/v1/institutions/{institution_id}/my/grades"
                            )
                            assert own_grades.status_code == 200
                            assert own_grades.json()[0]["points"] == "5.00"
                            app.dependency_overrides[current_user] = lambda: (
                                CurrentUser(guardian, "guardian@example.test")
                            )
                            own_attendance = await client.get(
                                f"/api/v1/institutions/{institution_id}/guardians/me/students/{student_record.id}/attendance"
                            )
                            assert own_attendance.status_code == 200
                            assert len(own_attendance.json()) == 1
                            assert "observation" not in own_attendance.json()[0]
                            denied_grades = await client.get(
                                f"/api/v1/institutions/{institution_id}/guardians/me/students/{student_record.id}/grades"
                            )
                            assert denied_grades.status_code == 403
                            app.dependency_overrides[current_user] = lambda: (
                                CurrentUser(teacher, "teacher@example.test")
                            )
                            roster = await client.get(
                                f"/api/v1/institutions/{institution_id}/groups/{group_id}/roster",
                                params={"session_id": str(class_session.id)},
                            )
                            assert roster.status_code == 200
                            assert roster.json()[0]["enrollment_id"] == str(
                                student_enrollment.id
                            )
                            report = await client.get(
                                f"/api/v1/institutions/{institution_id}/groups/{group_id}/attendance/summary"
                            )
                            assert report.status_code == 200
                            assert report.json()["justified"] == 1
                        with pytest.raises(HTTPException) as bypass_closure:
                            async with factory() as session:
                                await academic_service.update(
                                    session,
                                    teacher,
                                    institution_id,
                                    "periods",
                                    period.id,
                                    {"status": "closed"},
                                )
                        assert bypass_closure.value.status_code == 409
                        async with factory.begin() as session:
                            second_activity = m.Activity(
                                institution_id=institution_id,
                                group_id=second_group_id,
                                author_id=teacher,
                                status="published",
                                content={
                                    "title": "Second group activity",
                                    "points": "5",
                                },
                            )
                            session.add(second_activity)
                            await session.flush()
                        async with factory() as session:
                            second_item = await gradebook_service.create_item(
                                session,
                                teacher,
                                institution_id,
                                second_group_id,
                                gradebook_schemas.ItemIn(
                                    activity_id=second_activity.id,
                                    category_id=category.id,
                                ),
                            )
                        async with factory() as session:
                            second_grade = await gradebook_service.record_grade(
                                session,
                                teacher,
                                institution_id,
                                second_item.id,
                                gradebook_schemas.GradeIn(
                                    enrollment_id=replacement.id,
                                    points=Decimal(4),
                                ),
                            )
                        async with factory() as session:
                            await gradebook_service.publish_grade(
                                session,
                                teacher,
                                institution_id,
                                second_grade.id,
                            )
                        async with factory() as session:
                            await gradebook_service.close_group(
                                session, teacher, institution_id, second_group_id
                            )
                        async with factory() as session:
                            await gradebook_service.close_school_year(
                                session, teacher, institution_id, period.starts_on.year
                            )
                        async with factory() as session:
                            year_period = await session.get(a.Period, period.id)
                            assert year_period is not None and year_period.status == "closed"
                            assignments = (
                                await session.scalars(
                                    select(a.TeachingAssignment).where(
                                        a.TeachingAssignment.group_id.in_(
                                            [group_id, second_group_id]
                                        )
                                    )
                                )
                            ).all()
                            assert assignments and all(
                                assignment.status == "ended" for assignment in assignments
                            )
                            with pytest.raises(HTTPException) as historical_access:
                                await group_access(session, teacher, institution_id, group_id)
                            assert historical_access.value.status_code == 404
                        async with factory() as session:
                            revoked = await student_service.revoke_guardian_link(
                                session, reviewer, institution_id, guardian_link.id
                            )
                            assert revoked.status == "revoked"
                        async with factory() as session:
                            with pytest.raises(HTTPException) as revoked_access:
                                await student_service.require_guardian_link(
                                    session,
                                    guardian,
                                    institution_id,
                                    student_record.id,
                                    attendance=True,
                                )
                            assert revoked_access.value.status_code == 403
                    finally:
                        app.dependency_overrides.clear()
                finally:
                    await transaction.rollback()
        finally:
            await engine.dispose()

    asyncio.run(scenario())


def test_attempt_solutions_follow_submission_and_release_policy():
    import uuid
    from types import SimpleNamespace

    from app.classroom.service import attempt_view

    question_id = str(uuid.uuid4())
    question = {
        "kind": "single",
        "prompt": "Which answer is correct?",
        "options": [{"id": "a", "text": "First"}, {"id": "b", "text": "Second"}],
        "expected": ["b"],
    }
    activity = SimpleNamespace(
        content={"snapshots": [{"id": question_id, "points": "1", "content": question}]}
    )
    attempt = SimpleNamespace(
        id=uuid.uuid4(),
        number=1,
        revision=0,
        status="in_progress",
        submitted_at=None,
        expires_at=None,
        answers={},
        grades={},
    )
    activity.content["show_solutions_on_submit"] = True
    view = attempt_view(attempt, activity)
    assert view["solutions"] is None
    assert "expected" not in view["questions"][0]

    attempt.status = "submitted"
    attempt.submitted_at = object()
    assert attempt_view(attempt, activity)["solutions"] == {question_id: ["Second"]}
    activity.content.pop("show_solutions_on_submit")
    assert attempt_view(attempt, activity)["solutions"] is None

    attempt.status = "released"
    assert attempt_view(attempt, activity)["solutions"] == {question_id: ["Second"]}
