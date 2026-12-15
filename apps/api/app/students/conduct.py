import uuid
from collections.abc import Sequence
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.models import Group, Offering, ProgramSubject, Subject
from app.academic.service import require_manager
from app.identity_access.models import now_utc
from app.students import repository
from app.students.models import ConductReport, Enrollment, StudentInstitutionRecord
from app.students.schemas import (
    Category,
    ConductReportIn,
    ConductReportOut,
    StudentConductOut,
)
from app.tenancy.repository import audit

POINTS: dict[Category, int] = {
    "very_minor": 5,
    "minor": 10,
    "serious": 20,
    "very_serious": 35,
    "critical": 50,
}


async def student_year_conduct(
    session: AsyncSession, actor: uuid.UUID, institution: uuid.UUID, group: uuid.UUID
) -> StudentConductOut:
    from app.classroom.policies import group_access

    if await group_access(session, actor, institution, group):
        raise HTTPException(403, "Student enrollment required")
    scope = await repository.student_conduct_scope(session, institution, group, actor)
    if scope is None:
        raise HTTPException(404, "Student enrollment unavailable")
    record_id, starts_on = scope
    year = starts_on.year
    timezone = ZoneInfo("America/Costa_Rica")
    reports = await repository.conduct_reports(
        session,
        institution,
        record_id,
        None,
        0,
        occurred_between=(
            datetime(year, 1, 1, tzinfo=timezone),
            datetime(year + 1, 1, 1, tzinfo=timezone),
        ),
    )
    return StudentConductOut(
        year=year,
        score=max(0, 100 - sum(report.reference_points for report in reports)),
        reports=[ConductReportOut.model_validate(report) for report in reports],
    )


async def scoped_record(
    session: AsyncSession,
    actor: uuid.UUID,
    institution_id: uuid.UUID,
    record_id: uuid.UUID,
    *,
    lock: bool = False,
) -> StudentInstitutionRecord:
    await require_manager(session, actor, institution_id)
    record = await repository.record(session, institution_id, record_id, lock=lock)
    if record is None:
        raise HTTPException(404, "Student unavailable")
    return record


async def create_report(
    session: AsyncSession,
    actor: uuid.UUID,
    institution_id: uuid.UUID,
    record_id: uuid.UUID,
    data: ConductReportIn,
    *,
    group_id: uuid.UUID | None = None,
) -> ConductReport:
    async with session.begin():
        subject_name = None
        if group_id is None:
            record = await scoped_record(
                session, actor, institution_id, record_id, lock=True
            )
        else:
            from app.classroom.policies import group_access

            await group_access(session, actor, institution_id, group_id, write=True)
            record = await repository.record(session, institution_id, record_id, lock=True)
            enrollment = await session.scalar(
                select(Enrollment.id).where(
                    Enrollment.institution_id == institution_id,
                    Enrollment.group_id == group_id,
                    Enrollment.record_id == record_id,
                    Enrollment.status == "active",
                )
            )
            if record is None or enrollment is None:
                raise HTTPException(404, "Active classroom enrollment unavailable")
            subject_name = await session.scalar(
                select(Subject.name)
                .join(ProgramSubject, ProgramSubject.subject_id == Subject.id)
                .join(Offering, Offering.program_subject_id == ProgramSubject.id)
                .join(Group, Group.offering_id == Offering.id)
                .where(
                    Group.id == group_id,
                    Group.institution_id == institution_id,
                    Offering.institution_id == institution_id,
                    ProgramSubject.institution_id == institution_id,
                    Subject.institution_id == institution_id,
                )
            )
        if record.status != "active":
            raise HTTPException(409, "An active student record is required")
        if data.occurred_at > now_utc():
            raise HTTPException(422, "An incident cannot be in the future")
        report = ConductReport(
            institution_id=institution_id,
            record_id=record_id,
            created_by=actor,
            subject_name=subject_name,
            reference_points=POINTS[data.category],
            **data.model_dump(),
        )
        session.add(report)
        await session.flush()
        audit(
            session,
            actor,
            "student.conduct_report_created",
            institution_id=institution_id,
            target_id=report.id,
        )
    return report


async def list_reports(
    session: AsyncSession,
    actor: uuid.UUID,
    institution_id: uuid.UUID,
    record_id: uuid.UUID,
    limit: int,
    offset: int,
) -> Sequence[ConductReport]:
    await scoped_record(session, actor, institution_id, record_id)
    return await repository.conduct_reports(
        session, institution_id, record_id, limit, offset
    )
