import uuid
from collections import Counter
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.models import (
    Group,
    Level,
    Offering,
    Period,
    Program,
    ProgramSubject,
    Subject,
    TeachingAssignment,
)
from app.academic.service import require_manager
from app.attendance.models import AttendanceEntry, AttendanceJustification
from app.attendance.service import staff_group_access
from app.documents_rag import curriculum
from app.gradebook import models as grade_models
from app.gradebook.service import group_result
from app.identity_access.models import InstitutionMembership, now_utc
from app.reports import schemas
from app.students.models import (
    Enrollment,
    SectionEnrollmentOrigin,
    SectionMembership,
    StudentInstitutionRecord,
)


async def attendance_totals(
    session: AsyncSession,
    institution: uuid.UUID,
    *,
    group_id: uuid.UUID | None = None,
    enrollment_id: uuid.UUID | None = None,
) -> schemas.AttendanceTotals:
    query = select(AttendanceEntry.status, func.count(AttendanceEntry.id)).where(
        AttendanceEntry.institution_id == institution
    )
    if group_id:
        query = query.where(AttendanceEntry.group_id == group_id)
    if enrollment_id:
        query = query.where(AttendanceEntry.enrollment_id == enrollment_id)
    counts = dict((await session.execute(query.group_by(AttendanceEntry.status))).all())
    justified_query = (
        select(func.count(AttendanceJustification.id))
        .join(AttendanceEntry, AttendanceEntry.id == AttendanceJustification.entry_id)
        .where(
            AttendanceJustification.institution_id == institution,
            AttendanceEntry.institution_id == institution,
            AttendanceJustification.status == "accepted",
        )
    )
    if group_id:
        justified_query = justified_query.where(AttendanceEntry.group_id == group_id)
    if enrollment_id:
        justified_query = justified_query.where(
            AttendanceEntry.enrollment_id == enrollment_id
        )
    return schemas.AttendanceTotals(
        present=counts.get("present", 0),
        absent=counts.get("absent", 0),
        late=counts.get("late", 0),
        justified=await session.scalar(justified_query) or 0,
    )


async def student_history(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    record_id: uuid.UUID,
) -> schemas.StudentHistory:
    await require_manager(session, actor, institution)
    record = await session.scalar(
        select(StudentInstitutionRecord).where(
            StudentInstitutionRecord.id == record_id,
            StudentInstitutionRecord.institution_id == institution,
        )
    )
    if record is None:
        raise HTTPException(404, "Student unavailable")
    rows = (
        await session.execute(
            select(Enrollment, Group, Offering, Period, Program, Level, Subject)
            .join(Group, Group.id == Enrollment.group_id)
            .join(Offering, Offering.id == Group.offering_id)
            .join(Period, Period.id == Offering.period_id)
            .join(Program, Program.id == Period.program_id)
            .join(ProgramSubject, ProgramSubject.id == Offering.program_subject_id)
            .outerjoin(
                Level,
                and_(
                    Level.id == ProgramSubject.level_id,
                    Level.institution_id == institution,
                ),
            )
            .join(Subject, Subject.id == ProgramSubject.subject_id)
            .where(
                Enrollment.institution_id == institution,
                Enrollment.record_id == record_id,
                Group.institution_id == institution,
                Offering.institution_id == institution,
                Period.institution_id == institution,
                Program.institution_id == institution,
                Subject.institution_id == institution,
            )
            .order_by(Enrollment.started_at.desc())
        )
    ).all()
    history = []
    for enrollment, group, _offering, period, program, level, subject in rows:
        attendance = await attendance_totals(
            session, institution, enrollment_id=enrollment.id
        )
        grade_count = await session.scalar(
            select(func.count(grade_models.GradeEntry.id)).where(
                grade_models.GradeEntry.institution_id == institution,
                grade_models.GradeEntry.enrollment_id == enrollment.id,
                grade_models.GradeEntry.status == "published",
            )
        )
        try:
            result = await group_result(
                session, actor, institution, group.id, enrollment.id
            )
            percent = result.result_percent
        except HTTPException as error:
            if error.status_code != 409:
                raise
            percent = None
        history.append(
            schemas.EnrollmentHistory(
                enrollment_id=enrollment.id,
                group_id=group.id,
                group_code=group.code,
                program_name=program.name,
                level_name=level.name if level else None,
                subject_name=subject.name,
                period_name=period.name,
                status=enrollment.status,
                started_at=enrollment.started_at,
                ended_at=enrollment.ended_at,
                attendance=attendance,
                published_grades=grade_count or 0,
                result_percent=percent,
            )
        )
    return schemas.StudentHistory(
        record_id=record.id,
        display_name=record.display_name,
        status=record.status,
        enrollments=history,
    )


async def group_report(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    group_id: uuid.UUID,
) -> schemas.GroupReport:
    group = await staff_group_access(session, actor, institution, group_id)
    offering = await session.get(Offering, group.offering_id)
    if offering is None or offering.institution_id != institution:
        raise HTTPException(404, "Offering unavailable")
    enrollments = (
        await session.scalars(
            select(Enrollment.id).where(
                Enrollment.group_id == group_id,
                Enrollment.institution_id == institution,
                Enrollment.status == "active",
            )
        )
    ).all()
    items = (
        await session.scalars(
            select(grade_models.GradeItem.id).where(
                grade_models.GradeItem.group_id == group_id,
                grade_models.GradeItem.institution_id == institution,
            )
        )
    ).all()
    published_rows = (
        await session.execute(
            select(
                grade_models.GradeEntry.item_id, grade_models.GradeEntry.enrollment_id
            ).where(
                grade_models.GradeEntry.group_id == group_id,
                grade_models.GradeEntry.institution_id == institution,
                grade_models.GradeEntry.status == "published",
            )
        )
    ).all()
    per_enrollment = Counter(
        enrollment_id for _item_id, enrollment_id in published_rows
    )
    complete = sum(
        1
        for enrollment_id in enrollments
        if items and per_enrollment[enrollment_id] == len(items)
    )
    return schemas.GroupReport(
        group_id=group_id,
        period_id=offering.period_id,
        active_enrollments=len(enrollments),
        attendance=await attendance_totals(session, institution, group_id=group_id),
        grade_items=len(items),
        published_grades=len(published_rows),
        complete_enrollments=complete,
        closed=group.status == "closed",
    )


async def period_report(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    period_id: uuid.UUID,
    *,
    program_id: uuid.UUID | None = None,
    level_id: uuid.UUID | None = None,
    group_id: uuid.UUID | None = None,
    cycle_id: uuid.UUID | None = None,
    section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    teacher_id: uuid.UUID | None = None,
    edition_id: uuid.UUID | None = None,
    as_of: datetime | None = None,
) -> schemas.PeriodReport:
    await require_manager(session, actor, institution)
    period = await session.scalar(
        select(Period).where(
            Period.id == period_id, Period.institution_id == institution
        )
    )
    if period is None:
        raise HTTPException(404, "Period unavailable")
    if program_id is not None and period.program_id != program_id:
        raise HTTPException(422, "Program does not match period")
    if teacher_id is not None and as_of is not None:
        raise HTTPException(
            422, "Teacher filtering requires the current assignment roster"
        )
    timestamp = as_of or now_utc()
    group_query = (
        select(Group.id)
        .join(Offering, Offering.id == Group.offering_id)
        .join(ProgramSubject, ProgramSubject.id == Offering.program_subject_id)
        .outerjoin(Level, Level.id == ProgramSubject.level_id)
        .where(
            Group.institution_id == institution,
            Offering.institution_id == institution,
            Offering.period_id == period_id,
        )
    )
    if level_id is not None:
        group_query = group_query.where(ProgramSubject.level_id == level_id)
    if cycle_id is not None:
        group_query = group_query.where(Level.cycle_id == cycle_id)
    if subject_id is not None:
        group_query = group_query.where(ProgramSubject.subject_id == subject_id)
    if group_id is not None:
        group_query = group_query.where(Group.id == group_id)
    if teacher_id is not None:
        group_query = group_query.where(
            Group.id.in_(
                select(TeachingAssignment.group_id)
                .join(
                    InstitutionMembership,
                    InstitutionMembership.id == TeachingAssignment.membership_id,
                )
                .where(
                    TeachingAssignment.institution_id == institution,
                    TeachingAssignment.status == "active",
                    InstitutionMembership.user_id == teacher_id,
                    InstitutionMembership.status == "active",
                )
            )
        )
    population = select(Enrollment.record_id).where(
        Enrollment.institution_id == institution,
        Enrollment.started_at <= timestamp,
        or_(Enrollment.ended_at.is_(None), Enrollment.ended_at > timestamp),
    )
    if section_id is not None:
        section_enrollments = (
            select(SectionEnrollmentOrigin.enrollment_id)
            .join(
                SectionMembership,
                SectionMembership.id == SectionEnrollmentOrigin.membership_id,
            )
            .where(
                SectionMembership.institution_id == institution,
                SectionMembership.section_id == section_id,
                SectionMembership.period_id == period_id,
                SectionMembership.started_at <= timestamp,
                or_(
                    SectionMembership.ended_at.is_(None),
                    SectionMembership.ended_at > timestamp,
                ),
                SectionEnrollmentOrigin.started_at <= timestamp,
                or_(
                    SectionEnrollmentOrigin.ended_at.is_(None),
                    SectionEnrollmentOrigin.ended_at > timestamp,
                ),
            )
        )
        population = population.where(Enrollment.id.in_(section_enrollments))
        group_query = group_query.where(
            Group.id.in_(
                select(Enrollment.group_id).where(
                    Enrollment.id.in_(section_enrollments)
                )
            )
        )
    group_ids = (await session.scalars(group_query.order_by(Group.code))).all()
    if edition_id is not None:
        eligible_groups = []
        for group in group_ids:
            context = await curriculum.group_context(session, institution, group)
            editions = await curriculum.resolve_editions(
                session, institution, context, as_of=timestamp.date()
            )
            if edition_id in editions:
                eligible_groups.append(group)
        group_ids = eligible_groups
    population = population.where(Enrollment.group_id.in_(group_ids)).distinct()
    return schemas.PeriodReport(
        period_id=period_id,
        status=period.status,
        unique_students=await session.scalar(
            select(func.count()).select_from(population.subquery())
        )
        or 0,
        as_of=timestamp,
        groups=[
            await group_report(session, actor, institution, group_id)
            for group_id in group_ids
        ],
    )
