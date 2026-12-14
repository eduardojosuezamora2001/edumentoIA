import asyncio
import json
import os
from datetime import date
from urllib.parse import urlsplit
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.academic import catalog_service, oversight
from app.academic import schemas as academic
from app.academic import service as setup
from app.attendance.models import AttendanceEntry, ClassSession
from app.core.config import get_settings
from app.identity_access.auth import CurrentUser
from app.identity_access.models import (
    OrganizationMembership,
    OrganizationMembershipRole,
    Profile,
    now_utc,
)
from app.main import app  # noqa: F401 - register all ORM models
from app.students import (
    academic_record,
    academic_summary,
    institution_transfers,
    sections,
)
from app.students import schemas as students
from app.students import service as enrollment
from app.students.models import Enrollment, StudentInstitutionRecord
from app.tenancy.models import GoverningOrganization
from app.tenancy.repository import role_by_name
from app.tenancy.schemas import DirectorIn, InstitutionIn, StaffInvitationIn
from app.tenancy.services import directors, staff
from app.tenancy.services.institutions import create_institution
from app.tenancy.services.teacher_classifications import TeacherAreasIn
from app.tenancy.territorial_models import TerritorialGrant


def test_mep_institution_lifecycle_with_rollback(monkeypatch):
    settings = get_settings()
    if os.getenv("EDUMENTOR_VERIFY_INSTITUTION_FLOW") != "1":
        pytest.skip("Explicit opt-in required for the PostgreSQL workflow")
    assert settings.database_url and settings.app_env in ("local", "test")
    url = make_url(settings.database_url)
    if url.host not in ("127.0.0.1", "localhost", "::1"):
        hostname = urlsplit(settings.supabase_url or "").hostname
        assert hostname and hostname.split(".")[0] in (url.username or "")
    asyncio.run(exercise(url, monkeypatch))


async def add_staff(session, director, center, person, role):
    _, token = await staff.invite_staff(
        session, director, center, StaffInvitationIn(email=person.email, role_name=role)
    )
    return await staff.accept_staff(session, person, token)


async def prepare_center(
    session, authority, approver, org, director, admin, teacher, item, year
):
    center = await create_institution(
        session,
        authority,
        org,
        InstitutionIn(name=f"Centro de prueba {year}", institution_type="college"),
        uuid4(),
    )
    assert center.status == "pending_setup"
    nomination = await directors.request_director(
        session,
        authority,
        center.id,
        DirectorIn(
            candidate_user_id=director.id,
            reason="Prueba del nombramiento institucional",
        ),
    )
    await directors.accept_director(session, director, nomination.id)
    await directors.approve_director(session, approver, nomination.id)
    assert (
        await directors.execute_director(session, authority, nomination.id)
    ).status == "executed"
    await add_staff(session, director, center.id, admin, "administrator")
    teacher_member = await add_staff(session, director, center.id, teacher, "teacher")

    async def create(resource, data):
        return await setup.create(
            session, admin.id, center.id, resource, data.model_dump()
        )

    program = await create(
        "programs",
        academic.ProgramIn(
            code="SEC",
            name="Secundaria",
            kind="formal",
            modality="academic",
            organization_mode="section_based",
            duration_unit="period",
            duration_value=1,
            status="active",
        ),
    )
    level = await create(
        "levels", academic.LevelIn(program_id=program.id, name="Séptimo", position=7)
    )
    period = await create(
        "periods",
        academic.PeriodIn(
            program_id=program.id,
            name=f"Lectivo {year}",
            starts_on=date(year, 1, 1),
            ends_on=date(year, 12, 31),
            status="active",
        ),
    )
    campus = await create(
        "campuses", academic.CampusIn(code="CENTRAL", name="Sede central")
    )
    section = await create(
        "sections",
        academic.SectionIn(
            program_id=program.id,
            period_id=period.id,
            level_id=level.id,
            code="7-1",
            name="Séptimo 1",
        ),
    )
    adoption = await catalog_service.adopt(
        session,
        authority.id,
        center.id,
        academic.CatalogAdoptionIn(
            item_id=item, program_id=program.id, level_id=level.id
        ),
        organization=org,
    )
    classroom = await catalog_service.assign_classroom(
        session,
        admin.id,
        center.id,
        academic.CatalogClassroomIn(
            program_subject_id=adoption.id,
            section_id=section.id,
            campus_id=campus.id,
            membership_id=teacher_member.id,
            capacity=20,
        ),
    )
    return center.id, section.id, classroom.group_id


class SummaryProvider:
    async def generate(self, system, message):
        payload = json.loads(message)
        assert payload["years"][0]["attendance"] == {"present": 1}
        assert "Persona de prueba" not in message and "example.test" not in message
        return {
            "overview": "Se registró una asistencia en el período disponible.",
            "evidence_years": [payload["years"][0]["year"]],
            "year_feedback": [
                {"year": year["year"], "feedback": "Este período tiene datos de asistencia."}
                for year in payload["years"]
            ],
            "career_ideas": [],
            "suggestions": [],
        }, {}


async def exercise(url, monkeypatch):
    engine = create_async_engine(url)
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            try:
                factory = async_sessionmaker(
                    connection,
                    expire_on_commit=False,
                    join_transaction_mode="create_savepoint",
                )
                await run_flow(factory, monkeypatch)
            finally:
                await transaction.rollback()
    finally:
        await engine.dispose()


async def run_flow(factory, monkeypatch):
    people = [CurrentUser(uuid4(), f"{uuid4()}@example.test", True) for _ in range(9)]
    authority, approver, dir1, dir2, admin1, admin2, teacher, learner, guardian = people
    async with factory.begin() as session:
        session.add_all([Profile(id=p.id, email=p.email) for p in people])
        org = GoverningOrganization(
            name=f"MEP prueba {uuid4()}",
            organization_type="MEP",
            status="active",
            evidence_ref="Prueba sin persistencia",
        )
        session.add(org)
        await session.flush()
        role = await role_by_name(session, "organization", "authority")
        for actor in (authority, approver):
            member = OrganizationMembership(
                organization_id=org.id,
                user_id=actor.id,
                verified_at=now_utc(),
            )
            session.add(member)
            await session.flush()
            session.add_all(
                [
                    OrganizationMembershipRole(
                        membership_id=member.id, role_id=role.id
                    ),
                    TerritorialGrant(
                        membership_id=member.id,
                        organization_id=org.id,
                        profile="mep_central",
                        granted_by=authority.id,
                        evidence_ref="Prueba sin persistencia",
                    ),
                ]
            )
    async with factory() as session:
        item = await catalog_service.create_item(
            session,
            authority.id,
            org.id,
            academic.CatalogItemIn(
                name="Matemáticas",
                code="MAT-7",
                kind="subject",
                cycle_code="mep_cycle_3",
                grade_position=7,
            ),
        )
        year = date.today().year
        origin, original_section, original_group = await prepare_center(
            session,
            authority,
            approver,
            org.id,
            dir1,
            admin1,
            teacher,
            item.id,
            year - 1,
        )
        destination, next_section, next_group = await prepare_center(
            session,
            authority,
            approver,
            org.id,
            dir2,
            admin2,
            teacher,
            item.id,
            year,
        )
        areas = TeacherAreasIn(
            items=["Estudios Sociales", "Matemáticas", "Informática"]
        )
        await oversight.update_teacher_areas(
            org.id, teacher.id, areas, session, authority
        )
        async with session.begin():
            assert (
                await oversight.teacher_areas(org.id, teacher.id, session, authority)
            )["items"] == areas.items
            with pytest.raises(HTTPException) as denied:
                await oversight.teacher_areas(org.id, teacher.id, session, teacher)
            assert denied.value.status_code == 403
        await oversight.update_teacher_areas(
            org.id,
            teacher.id,
            TeacherAreasIn(items=["Matemáticas"]),
            session,
            authority,
        )
        await add_staff(session, dir1, origin, learner, "student")
        await add_staff(session, dir1, origin, guardian, "guardian")
        record = await enrollment.create_student(
            session,
            admin1.id,
            origin,
            students.StudentIn(
                display_name="Persona de prueba",
                linked_user_id=learner.id,
            ),
        )
        link = await enrollment.link_guardian(
            session,
            admin1.id,
            origin,
            record.id,
            students.GuardianLinkIn(
                guardian_user_id=guardian.id,
                relationship_type="madre",
                evidence_ref="Documento ficticio verificado",
            ),
        )
        await sections.place(
            session,
            admin1.id,
            origin,
            record.id,
            students.SectionPlacementIn(
                section_id=original_section,
                reason="Matrícula institucional de prueba",
            ),
        )
        async with session.begin():
            enrolled = await session.scalar(
                select(Enrollment).filter_by(
                    record_id=record.id,
                    group_id=original_group,
                    status="active",
                )
            )
            assert enrolled is not None
            lesson = ClassSession(
                institution_id=origin,
                group_id=original_group,
                occurs_on=date(year - 1, 6, 1),
                label="Lección de prueba",
                created_by=teacher.id,
            )
            session.add(lesson)
            await session.flush()
            session.add(
                AttendanceEntry(
                    institution_id=origin,
                    group_id=original_group,
                    session_id=lesson.id,
                    enrollment_id=enrolled.id,
                    status="present",
                    recorded_by=teacher.id,
                )
            )
        monkeypatch.setattr(
            get_settings(), "transfer_pilot_institutions", {origin, destination}
        )
        transfer = await institution_transfers.request_transfer(
            session,
            admin1.id,
            origin,
            students.TransferRequestIn(
                record_id=record.id,
                destination_id=destination,
                guardian_link_id=link.id,
                evidence_verified=True,
                evidence_ref="Documento ficticio verificado",
            ),
        )
        decision = await institution_transfers.decide(
            session,
            admin2.id,
            destination,
            transfer.id,
            students.TransferDecisionIn(section_id=next_section, note="Existe cupo"),
        )
        assert decision.decided_at is not None
        complete = await institution_transfers.confirm(
            session,
            guardian.id,
            origin,
            transfer.id,
            decision.decided_at,
        )
        assert complete.status == "completed"
        async with session.begin():
            moved = await session.scalar(
                select(StudentInstitutionRecord).filter_by(
                    institution_id=destination,
                    student_id=record.student_id,
                )
            )
            assert moved is not None
            assert await session.scalar(
                select(Enrollment.id).filter_by(
                    record_id=moved.id,
                    group_id=next_group,
                    status="active",
                )
            )
            assert await session.scalar(
                select(Enrollment.id).filter_by(
                    record_id=record.id,
                    group_id=original_group,
                    status="transferred",
                )
            )
            history = await academic_record.own_history(
                session, learner.id, destination
            )
            assert {row.institution_id for row in history} == {origin, destination}
        monkeypatch.setattr(get_settings(), "ai_api_url", "https://example.test")
        monkeypatch.setattr(get_settings(), "ai_chat_model", "test")
        queued = await academic_summary.request_summary(
            session, learner.id, destination, "es-CR"
        )
        assert queued.status == "queued"
    claimed = await academic_summary.claim(factory)
    assert claimed and claimed[0] == (destination, learner.id)
    await academic_summary.run_job(factory, claimed, SummaryProvider())
    async with factory() as session:
        summary = await academic_summary.read_summary(session, learner.id, destination)
        assert summary.result is not None
        assert summary.result.evidence_years == [year - 1]
