"""Independent PostgreSQL connections; only a dedicated synthetic schema is committed."""

import asyncio
import uuid
from datetime import timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.academic.models import Group
from app.classroom import generation_worker, service
from app.classroom import models as m
from app.classroom import schemas as s
from app.core.config import get_settings
from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    Profile,
    Role,
    now_utc,
)
from app.students import models as student_models
from app.tenancy.models import Institution


def test_concurrent_claims_attempt_start_and_stale_autosave():
    settings = get_settings()
    if not settings.database_url or settings.app_env not in ("local", "test"):
        pytest.skip("Requires authorized Supabase test connection")

    async def scenario():
        schema = "concurrency_test_" + uuid.uuid4().hex
        admin_engine = create_async_engine(settings.database_url)
        scoped_engine = None
        created = False
        tables = (
            "question_generation_jobs",
            "classroom_activities",
            "assessment_attempts",
            "classroom_participants",
            "institutions",
            "class_groups",
            "institution_memberships",
            "teaching_assignments",
            "roles",
            "role_permissions",
            "institution_membership_roles",
            "profiles",
            "administrative_audit_events",
            "students",
            "student_institution_records",
            "enrollments",
        )
        try:
            async with admin_engine.begin() as connection:
                await connection.execute(text(f'CREATE SCHEMA "{schema}"'))
                for table in tables:
                    # LIKE copies column/index/check structure, not references to real rows.
                    await connection.execute(
                        text(
                            f'CREATE TABLE "{schema}"."{table}" (LIKE public."{table}" INCLUDING ALL)'
                        )
                    )
            created = True
            scoped_engine = create_async_engine(
                settings.database_url,
                execution_options={"schema_translate_map": {None: schema}},
                pool_size=8,
                max_overflow=0,
            )

            @event.listens_for(scoped_engine.sync_engine, "connect")
            def search_path(dbapi_connection, _record):
                cursor = dbapi_connection.cursor()
                cursor.execute(f'SET search_path TO "{schema}", pg_catalog')
                cursor.close()

            factory = async_sessionmaker(scoped_engine, expire_on_commit=False)
            actor, institution, group_id, activity_id = [uuid.uuid4() for _ in range(4)]
            async with factory.begin() as session:
                session.add(Profile(id=actor, email="concurrency@example.test"))
                session.add(
                    Institution(
                        id=institution,
                        name="Synthetic concurrency",
                        governing_organization_id=uuid.uuid4(),
                        institution_type="test",
                        creation_key=uuid.uuid4(),
                        created_by=actor,
                        status="active",
                    )
                )
                session.add(
                    Group(
                        id=group_id,
                        institution_id=institution,
                        campus_id=uuid.uuid4(),
                        offering_id=uuid.uuid4(),
                        code="CONCURRENT",
                        capacity=20,
                        status="active",
                    )
                )
                member = InstitutionMembership(
                    institution_id=institution, user_id=actor
                )
                session.add(member)
                await session.flush()
                role = Role(name="student", scope_type="institution")
                session.add(role)
                await session.flush()
                session.add(
                    InstitutionMembershipRole(membership_id=member.id, role_id=role.id)
                )
                student_identity = student_models.Student()
                session.add(student_identity)
                await session.flush()
                record = student_models.StudentInstitutionRecord(
                    institution_id=institution,
                    student_id=student_identity.id,
                    linked_user_id=actor,
                    display_name="Concurrent student",
                )
                session.add(record)
                await session.flush()
                session.add(
                    student_models.Enrollment(
                        institution_id=institution,
                        record_id=record.id,
                        group_id=group_id,
                    )
                )
                session.add(
                    m.Participant(
                        institution_id=institution,
                        group_id=group_id,
                        membership_id=member.id,
                    )
                )
                content = s.ActivityIn(
                    title="Synthetic concurrent exam",
                    kind="exam",
                    opens_at=now_utc() - timedelta(hours=1),
                    closes_at=now_utc() + timedelta(hours=1),
                    points="1",
                    questions=[],
                ).model_dump(mode="json")
                question = s.QuestionIn(
                    kind="short",
                    prompt="Explain networks",
                    points="1",
                    subject_id=uuid.uuid4(),
                    state="approved",
                ).model_dump(mode="json")
                content["snapshots"] = [
                    {"id": str(uuid.uuid4()), "points": "1", "content": question}
                ]
                session.add(
                    m.Activity(
                        id=activity_id,
                        institution_id=institution,
                        group_id=group_id,
                        author_id=actor,
                        status="published",
                        content=content,
                    )
                )
                for _ in range(4):
                    session.add(
                        m.GenerationJob(
                            institution_id=institution,
                            group_id=group_id,
                            owner_id=actor,
                            request_id=uuid.uuid4(),
                            request={},
                        )
                    )
            claims = await asyncio.gather(
                *(generation_worker.claim(factory) for _ in range(8))
            )
            ids = [value[0] for value in claims if value]
            assert len(ids) == len(set(ids)) == 4

            async def start():
                async with factory() as session:
                    return await service.start(session, actor, institution, activity_id)

            starts = await asyncio.gather(*(start() for _ in range(8)))
            assert len({value["id"] for value in starts}) == 1
            attempt_id = starts[0]["id"]

            async def save():
                async with factory() as session:
                    try:
                        await service.save(
                            session,
                            actor,
                            institution,
                            attempt_id,
                            s.AnswersIn(revision=0, answers={}),
                        )
                        return 200
                    except HTTPException as error:
                        return error.status_code

            statuses = await asyncio.gather(*(save() for _ in range(8)))
            assert statuses.count(200) == 1 and statuses.count(409) == 7
        finally:
            if scoped_engine:
                await scoped_engine.dispose()
            if created:
                assert schema.startswith("concurrency_test_") and len(schema) == 49
                async with admin_engine.begin() as connection:
                    await connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
            await admin_engine.dispose()

    asyncio.run(scenario())
