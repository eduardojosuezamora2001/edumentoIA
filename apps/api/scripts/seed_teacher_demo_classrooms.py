"""Populate and verify demo classrooms in the four colleges or four schools."""

import argparse
import asyncio
from datetime import date
from urllib.parse import urlparse

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.academic import models as a
from app.attendance.router import group_roster
from app.classroom.routes.groups import classrooms
from app.core.config import get_settings
from app.identity_access.auth import CurrentUser
from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    Role,
)
from app.students.models import Enrollment, Student, StudentInstitutionRecord
from app.tenancy.models import (
    EducationalCircuit,
    Institution,
    InstitutionCircuitAssignment,
)
from app.tenancy.repository import audit
from scripts.seed_academic_demo import authorize_actor, demo_id, upsert_demo
from scripts.seed_mep_territorial_demo import (
    ORG,
    PILOT_CENTERS,
    PROJECT,
    SOURCE,
    profile_id,
)
from scripts.territorial_demo_names import student_name

SUBJECTS = ("Español", "Matemáticas", "Ciencias", "Inglés", "Estudios Sociales")


async def seed_center(session, center, membership, actor):
    scope = {"institution_id": center.id}

    def key(suffix):
        return demo_id(center.id, f"territorial-teacher-{suffix}")

    campus = await upsert_demo(
        session,
        a.Campus,
        key("campus"),
        **scope,
        code="DEMO-AULAS",
        name="Sede de aulas demo",
        status="active",
    )
    program = await upsert_demo(
        session,
        a.Program,
        key("program"),
        **scope,
        code="DEMO-AULAS",
        name="Programa de aulas demo",
        description="Datos ficticios de prueba",
        kind="independent",
        modality="Presencial",
        organization_mode="course_based",
        allow_direct_enrollment=True,
        duration_unit="period",
        duration_value=1,
        status="active",
    )
    level = await upsert_demo(
        session,
        a.Level,
        key("level"),
        **scope,
        program_id=program.id,
        name="Nivel demo",
        position=1,
    )
    period = await upsert_demo(
        session,
        a.Period,
        key("period"),
        **scope,
        program_id=program.id,
        name="Período de aulas demo",
        starts_on=date(2026, 11, 1),
        ends_on=date(2027, 4, 30),
        status="active",
    )
    groups = []
    for number, name in enumerate(SUBJECTS, 1):
        tag = f"{number:02}"
        code = f"DEMO-AULA-{tag}"
        subject = await upsert_demo(
            session,
            a.Subject,
            key(f"subject-{tag}"),
            **scope,
            code=code,
            name=f"{name} · DEMO",
            status="active",
        )
        plan = await upsert_demo(
            session,
            a.ProgramSubject,
            key(f"plan-{tag}"),
            **scope,
            program_id=program.id,
            level_id=level.id,
            subject_id=subject.id,
        )
        offering = await upsert_demo(
            session,
            a.Offering,
            key(f"offering-{tag}"),
            **scope,
            program_subject_id=plan.id,
            program_id=program.id,
            period_id=period.id,
            status="active",
        )
        group = await upsert_demo(
            session,
            a.Group,
            key(f"group-{tag}"),
            **scope,
            offering_id=offering.id,
            campus_id=campus.id,
            code=code,
            capacity=20,
            status="active",
        )
        await upsert_demo(
            session,
            a.TeachingAssignment,
            key(f"teacher-{tag}"),
            **scope,
            membership_id=membership,
            group_id=group.id,
            status="active",
            assigned_by=actor,
        )
        people, records, enrollments = [], [], []
        for row in range(1, 16):
            seq = f"{tag}-{row:02}"
            student_id, record_id = key(f"student-{seq}"), key(f"record-{seq}")
            people.append({"id": student_id})
            records.append(
                {
                    **scope,
                    "id": record_id,
                    "student_id": student_id,
                    "display_name": student_name(number * 15 + row - 16),
                    "status": "active",
                }
            )
            enrollments.append(
                {
                    **scope,
                    "id": key(f"enrollment-{seq}"),
                    "record_id": record_id,
                    "group_id": group.id,
                    "status": "active",
                    "manual_origin": "direct",
                }
            )
        for model, values in (
            (Student, people),
            (StudentInstitutionRecord, records),
            (Enrollment, enrollments),
        ):
            await session.execute(
                insert(model)
                .values(values)
                .on_conflict_do_nothing(index_elements=[model.id])
            )
        groups.append(group.id)
    return groups


async def run(apply, verify_only, schools=False):
    settings = get_settings()
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is required")
    url = make_url(settings.database_url)
    if (
        settings.app_env not in ("local", "test")
        or not settings.supabase_url
        or urlparse(settings.supabase_url).hostname != f"{PROJECT}.supabase.co"
        or (PROJECT not in (url.username or "") and PROJECT not in (url.host or ""))
    ):
        raise RuntimeError("The authorized eduMentor test connection is required")
    engine = create_async_engine(url, connect_args={"connect_timeout": 8})
    try:
        async with (
            async_sessionmaker(engine, expire_on_commit=False)() as session,
            session.begin() as transaction,
        ):
            if not verify_only:
                await session.execute(text("SELECT pg_advisory_xact_lock(20261126, 5)"))
            teacher_alias = "teacher-b" if schools else "teacher"
            center_kind = "Escuela" if schools else "Colegio"
            teacher = await profile_id(session, teacher_alias)
            actor = await profile_id(session, "director")
            user = CurrentUser(teacher, f"{teacher_alias}@edumentor.example.test", True)
            targets = (
                await session.execute(
                    select(Institution, InstitutionMembership.id)
                    .join(
                        InstitutionCircuitAssignment,
                        InstitutionCircuitAssignment.institution_id == Institution.id,
                    )
                    .join(
                        EducationalCircuit,
                        EducationalCircuit.id
                        == InstitutionCircuitAssignment.circuit_id,
                    )
                    .join(
                        InstitutionMembership,
                        InstitutionMembership.institution_id == Institution.id,
                    )
                    .join(
                        InstitutionMembershipRole,
                        InstitutionMembershipRole.membership_id
                        == InstitutionMembership.id,
                    )
                    .join(Role, Role.id == InstitutionMembershipRole.role_id)
                    .where(
                        Institution.governing_organization_id == ORG,
                        Institution.status == "active",
                        Institution.name.like(f"DEMO 2026 {center_kind} %"),
                        Institution.id.not_in(PILOT_CENTERS),
                        EducationalCircuit.source_ref == SOURCE,
                        InstitutionCircuitAssignment.ends_at.is_(None),
                        InstitutionMembership.user_id == teacher,
                        InstitutionMembership.status == "active",
                        Role.name == "teacher",
                        Role.scope_type == "institution",
                    )
                    .order_by(Institution.name)
                )
            ).all()
            if len(targets) != 4:
                raise RuntimeError(
                    f"Expected exactly four demo centers of type {center_kind}"
                )
            for center, membership in targets:
                await authorize_actor(session, actor, center.id)
                if not verify_only:
                    groups = await seed_center(session, center, membership, actor)
                    audit(
                        session,
                        actor,
                        "academic.demo_teacher_classrooms",
                        organization_id=ORG,
                        institution_id=center.id,
                        target_id=center.id,
                        reason="Aulas y matrículas ficticias",
                    )
                    await session.flush()
                else:
                    groups = [
                        demo_id(center.id, f"territorial-teacher-group-{number:02}")
                        for number in range(1, 6)
                    ]
                visible = await classrooms(center.id, session, user)
                assert set(groups) <= {room["id"] for room in visible}
                for group in groups:
                    roster = await group_roster(center.id, group, session, user)
                    assert len(roster) == 15
                print(
                    f"{center.name}: {len(groups)} aulas x 15 estudiantes",
                    flush=True,
                )
            if not apply and not verify_only:
                await transaction.rollback()
            print(
                "Persisted data verified"
                if verify_only
                else "Pilot committed"
                if apply
                else "Preview rolled back"
            )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--apply", action="store_true")
    modes.add_argument("--verify-only", action="store_true")
    parser.add_argument("--schools", action="store_true")
    args = parser.parse_args()
    asyncio.run(run(args.apply, args.verify_only, args.schools))
