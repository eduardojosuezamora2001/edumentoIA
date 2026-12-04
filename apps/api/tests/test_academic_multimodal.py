import asyncio
import uuid
from datetime import timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.academic import service as academic
from app.attendance.models import AttendanceEntry, ClassSession
from app.core.config import get_settings
from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    Profile,
    Role,
    now_utc,
)
from app.reports.service import period_report
from app.students import group_transfers, sections, service
from app.students import models as m
from app.students import schemas as s
from app.tenancy.models import GoverningOrganization, Institution


def test_local_postgres_multimodal_section_transfer():
    settings = get_settings()
    if not settings.database_url or make_url(settings.database_url).host not in (
        "localhost",
        "127.0.0.1",
        "::1",
    ):
        pytest.skip("Requires a migrated local PostgreSQL test database")

    async def scenario():
        engine = create_async_engine(settings.database_url)
        try:
            async with (
                engine.connect() as connection,
                connection.begin() as transaction,
            ):
                factory = async_sessionmaker(
                    connection,
                    expire_on_commit=False,
                    join_transaction_mode="create_savepoint",
                )
                async with factory.begin() as session:
                    manager = Profile(id=uuid.uuid4(), email="manager@example.test")
                    teacher = Profile(id=uuid.uuid4(), email="teacher@example.test")
                    session.add_all([manager, teacher])
                    await session.flush()
                    institution_ids = []
                    for kind in ("MEP", "INA", "OTHER"):
                        organization = GoverningOrganization(
                            name=f"Demo {kind}",
                            organization_type=kind,
                            evidence_ref="Synthetic test fixture",
                            status="active",
                        )
                        session.add(organization)
                        await session.flush()
                        institution = Institution(
                            name=f"Demo {kind}",
                            institution_type="test",
                            creation_key=uuid.uuid4(),
                            governing_organization_id=organization.id,
                            created_by=manager.id,
                            status="active",
                        )
                        session.add(institution)
                        await session.flush()
                        institution_ids.append(institution.id)
                        for person, role_name in [
                            (manager, "director"),
                            (teacher, "teacher"),
                        ]:
                            role_id = await session.scalar(
                                select(Role.id).where(
                                    Role.scope_type == "institution",
                                    Role.name == role_name,
                                )
                            )
                            member = InstitutionMembership(
                                institution_id=institution.id,
                                user_id=person.id,
                                status="active",
                            )
                            session.add(member)
                            await session.flush()
                            session.add(
                                InstitutionMembershipRole(
                                    membership_id=member.id, role_id=role_id
                                )
                            )

                async def create(institution, resource, **data):
                    async with factory() as session:
                        return await academic.create(
                            session, manager.id, institution, resource, data
                        )

                async def program_for(institution, mode):
                    return await create(
                        institution,
                        "programs",
                        code=mode,
                        name=mode,
                        kind="independent",
                        modality="onsite",
                        organization_mode=mode,
                        duration_unit="week",
                        duration_value=4,
                        status="active",
                        allow_direct_enrollment=mode != "section_based",
                    )

                school, training, independent = institution_ids
                await program_for(school, "section_based")
                hybrid = await program_for(school, "hybrid")
                independent_program = await program_for(independent, "section_based")
                course = await program_for(training, "course_based")
                today = now_utc().date()

                async def section_base(institution, program):
                    cycle = await create(
                        institution,
                        "cycles",
                        program_id=program.id,
                        name="Cycle",
                        position=1,
                    )
                    level = await create(
                        institution,
                        "levels",
                        program_id=program.id,
                        cycle_id=cycle.id,
                        name="First",
                        position=1,
                    )
                    period = await create(
                        institution,
                        "periods",
                        program_id=program.id,
                        name="Term",
                        starts_on=today,
                        ends_on=today + timedelta(days=5),
                        status="active",
                    )
                    return level, period

                async def section(institution, program, level, period, code):
                    return await create(
                        institution,
                        "sections",
                        program_id=program.id,
                        period_id=period.id,
                        level_id=level.id,
                        code=code,
                        name=f"Section {code}",
                        status="active",
                    )

                level, period = await section_base(school, hybrid)
                first = await section(school, hybrid, level, period, "A")
                second = await section(school, hybrid, level, period, "B")
                private_level, private_period = await section_base(
                    independent, independent_program
                )
                other = await section(
                    independent, independent_program, private_level, private_period, "A"
                )
                course_period = await create(
                    training,
                    "periods",
                    program_id=course.id,
                    name="Term",
                    starts_on=today,
                    ends_on=today + timedelta(days=5),
                    status="active",
                )

                async def groups_for(institution, program, period, level_id, codes):
                    campus = await create(
                        institution, "campuses", code="X", name="Campus"
                    )
                    subject = await create(
                        institution, "subjects", code="DEMO", name="Subject"
                    )
                    link = await create(
                        institution,
                        "program-subjects",
                        program_id=program.id,
                        subject_id=subject.id,
                        level_id=level_id,
                    )
                    offering = await create(
                        institution,
                        "offerings",
                        program_subject_id=link.id,
                        period_id=period.id,
                        status="active",
                    )
                    return [
                        await create(
                            institution,
                            "groups",
                            offering_id=offering.id,
                            campus_id=campus.id,
                            code=code,
                            capacity=20,
                            status="active",
                        )
                        for code in codes
                    ]

                shared, origin, destination, adjusted = await groups_for(
                    school,
                    hybrid,
                    period,
                    level.id,
                    ["shared", "origin", "destination", "adjusted"],
                )
                module, evening_module = await groups_for(
                    training, course, course_period, None, ["module", "evening"]
                )
                for current, group in [
                    (first, shared),
                    (first, origin),
                    (second, shared),
                    (second, destination),
                ]:
                    await create(
                        school,
                        "section-groups",
                        section_id=current.id,
                        group_id=group.id,
                        required=True,
                    )
                async with factory() as session:
                    trainee = await service.create_student(
                        session,
                        manager.id,
                        training,
                        s.StudentIn(display_name="Demo trainee"),
                    )
                async with factory() as session:
                    direct = await service.enroll(
                        session,
                        manager.id,
                        training,
                        trainee.id,
                        s.EnrollmentIn(group_id=module.id),
                    )
                assert direct.manual_origin == "direct"
                request = s.GroupTransferIn(
                    group_id=evening_module.id, reason="Schedule change"
                )
                async with factory() as session:
                    move = await group_transfers.preview(
                        session, manager.id, training, direct.id, request
                    )
                    assert move.closed == [module.id] and move.added == [
                        evening_module.id
                    ]
                async with factory() as session:
                    applied = await group_transfers.confirm(
                        session, manager.id, training, direct.id, request
                    )
                async with factory() as session:
                    again = await group_transfers.confirm(
                        session, manager.id, training, direct.id, request
                    )
                    assert again.destination_id == applied.destination_id
                    assert (
                        await session.get(m.Enrollment, direct.id)
                    ).status == "transferred"
                async with factory() as session:
                    learner = await service.create_student(
                        session,
                        manager.id,
                        school,
                        s.StudentIn(display_name="Demo learner"),
                    )
                place = s.SectionPlacementIn(
                    section_id=first.id, reason="Initial placement"
                )
                async with factory() as session:
                    with pytest.raises(HTTPException) as denied:
                        await sections.place(
                            session, teacher.id, school, learner.id, place
                        )
                    assert denied.value.status_code == 403
                async with factory() as session:
                    placement = await sections.place(
                        session, manager.id, school, learner.id, place
                    )
                async with factory() as session:
                    with pytest.raises(HTTPException):
                        await sections.place(
                            session, manager.id, school, learner.id, place
                        )
                async with factory.begin() as session:
                    original = {
                        row.group_id: row
                        for row in (
                            await session.scalars(
                                select(m.Enrollment).where(
                                    m.Enrollment.record_id == learner.id
                                )
                            )
                        ).all()
                    }
                    assert len(original) == 2
                    lesson = ClassSession(
                        institution_id=school,
                        group_id=origin.id,
                        occurs_on=today,
                        label="Lesson",
                        created_by=manager.id,
                    )
                    session.add(lesson)
                    await session.flush()
                    entry = AttendanceEntry(
                        institution_id=school,
                        group_id=origin.id,
                        session_id=lesson.id,
                        enrollment_id=original[origin.id].id,
                        status="present",
                        recorded_by=manager.id,
                    )
                    session.add(entry)
                async with factory() as session:
                    counts = await period_report(
                        session, manager.id, school, period.id, section_id=first.id
                    )
                    assert counts.unique_students == 1 and len(counts.groups) == 2
                link = await create(
                    school,
                    "section-groups",
                    section_id=first.id,
                    group_id=adjusted.id,
                    required=True,
                )
                async with factory() as session:
                    temporary = await session.scalar(
                        select(m.Enrollment).where(
                            m.Enrollment.group_id == adjusted.id,
                            m.Enrollment.record_id == learner.id,
                        )
                    )
                    assert temporary.status == "active"
                async with factory() as session:
                    await academic.update(
                        session,
                        manager.id,
                        school,
                        "section-groups",
                        link.id,
                        {
                            "section_id": first.id,
                            "group_id": adjusted.id,
                            "required": False,
                        },
                    )
                async with factory() as session:
                    withdrawn = await session.get(m.Enrollment, temporary.id)
                    assert withdrawn.status == "withdrawn"
                transfer = s.SectionTransferIn(
                    previous_id=placement.id,
                    section_id=second.id,
                    reason="Internal transfer",
                )
                async with factory() as session:
                    with pytest.raises(HTTPException):
                        await sections.preview_transfer(
                            session,
                            manager.id,
                            school,
                            learner.id,
                            transfer.model_copy(update={"section_id": other.id}),
                        )
                async with factory() as session:
                    preview = await sections.preview_transfer(
                        session, manager.id, school, learner.id, transfer
                    )
                    assert (
                        preview.kept == [shared.id]
                        and preview.closed == [origin.id]
                        and preview.added == [destination.id]
                    )
                async with factory() as session:
                    moved = await sections.place(
                        session, manager.id, school, learner.id, transfer
                    )
                async with factory() as session:
                    retried = await sections.place(
                        session, manager.id, school, learner.id, transfer
                    )
                    assert retried.id == moved.id
                async with factory() as session:
                    current = {
                        row.group_id: row
                        for row in (
                            await session.scalars(
                                select(m.Enrollment).where(
                                    m.Enrollment.record_id == learner.id
                                )
                            )
                        ).all()
                    }
                    assert len(current) == 4
                    assert current[shared.id].id == original[shared.id].id
                    assert current[origin.id].status == "transferred"
                    assert (
                        await session.get(AttendanceEntry, entry.id)
                    ).enrollment_id == current[origin.id].id
                    assert current[destination.id].status == "active"
                await transaction.rollback()
        finally:
            await engine.dispose()

    asyncio.run(scenario())
