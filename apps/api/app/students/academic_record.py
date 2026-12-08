from fastapi import HTTPException
from sqlalchemy import and_, select

from app.academic.models import (
    Group,
    Offering,
    Period,
    ProgramSubject,
    Section,
    Subject,
    TeachingAssignment,
)
from app.classroom.models import Activity
from app.identity_access.models import InstitutionMembership, Profile
from app.students import models, repository, schemas, service
from app.tenancy.models import Institution


async def details(session, record, *, guardian=None, include_activities=False):
    institution = record.institution_id
    tenant = await session.get(Institution, institution)
    rows = (
        await session.execute(
            select(
                models.Enrollment,
                Group.code,
                Period.name,
                Period.starts_on,
                Subject.name,
            )
            .join(Group, Group.id == models.Enrollment.group_id)
            .join(Offering, Offering.id == Group.offering_id)
            .join(Period, Period.id == Offering.period_id)
            .join(ProgramSubject, ProgramSubject.id == Offering.program_subject_id)
            .join(Subject, Subject.id == ProgramSubject.subject_id)
            .where(
                models.Enrollment.record_id == record.id,
                models.Enrollment.institution_id == institution,
                Group.institution_id == institution,
                Offering.institution_id == institution,
                Period.institution_id == institution,
                ProgramSubject.institution_id == institution,
                Subject.institution_id == institution,
            )
            .order_by(
                Period.starts_on.desc(), Group.code, models.Enrollment.started_at.desc()
            )
        )
    ).all()
    activities = []
    teacher_names = {}
    current_sections = []
    if include_activities:
        active_groups = {
            item.group_id
            for item, *_ in rows
            if item.status == "active" and record.status == "active"
        }
        current_sections = list(
            await session.scalars(
                select(Section.name)
                .join_from(
                    models.SectionMembership,
                    Section,
                    Section.id == models.SectionMembership.section_id,
                )
                .where(
                    models.SectionMembership.record_id == record.id,
                    models.SectionMembership.institution_id == institution,
                    models.SectionMembership.ended_at.is_(None),
                    Section.institution_id == institution,
                    Section.status == "active",
                )
                .order_by(Section.name)
            )
        )
        if active_groups:
            teachers = await session.execute(
                select(TeachingAssignment.group_id, Profile.display_name)
                .join(
                    InstitutionMembership,
                    and_(
                        InstitutionMembership.id == TeachingAssignment.membership_id,
                        InstitutionMembership.institution_id == institution,
                    ),
                )
                .join(Profile, Profile.id == InstitutionMembership.user_id)
                .where(
                    TeachingAssignment.institution_id == institution,
                    TeachingAssignment.group_id.in_(active_groups),
                    TeachingAssignment.status == "active",
                    InstitutionMembership.status == "active",
                )
                .order_by(Profile.display_name)
            )
            for group_id, name in teachers:
                if name:
                    teacher_names.setdefault(group_id, []).append(name)
        for activity in (
            await session.scalars(
                select(Activity)
                .where(
                    Activity.institution_id == institution,
                    Activity.group_id.in_(active_groups),
                    Activity.status.in_(("published", "closed")),
                )
                .order_by(Activity.id)
            )
        ).all():
            activities.append(
                schemas.LinkedActivityOut(
                    id=activity.id,
                    group_id=activity.group_id,
                    title=activity.content.get("title", ""),
                    kind=activity.content.get("kind", ""),
                    due_at=activity.content.get("closes_at"),
                )
            )
    return schemas.AcademicRecordOut(
        record_id=record.id,
        institution_id=institution,
        institution_name=tenant.name,
        student_name=record.display_name,
        current_sections=current_sections,
        enrollments=[
            schemas.AcademicEnrollmentOut(
                group_id=item.group_id,
                group=group,
                period=period,
                year=starts_on.year,
                status=item.status,
                started_at=item.started_at,
                ended_at=item.ended_at,
                subject_name=subject_name,
                teacher_names=teacher_names.get(item.group_id, [])
                if item.status == "active"
                else [],
            )
            for item, group, period, starts_on, subject_name in rows
        ],
        attendance=await service.attendance_for_record(session, institution, record.id)
        if guardian is None or guardian.can_view_attendance
        else [],
        grades=await service.grades_for_record(session, institution, record.id)
        if guardian is None or guardian.can_view_grades
        else [],
        conduct=[
            schemas.ConductReportOut.model_validate(item)
            for item in await repository.conduct_reports(
                session, institution, record.id, None, 0
            )
        ],
        activities=activities,
    )


async def own_history(session, actor, institution):
    anchor = await service.own_student_record(session, actor, institution)
    records = (
        await session.scalars(
            select(models.StudentInstitutionRecord)
            .where(
                models.StudentInstitutionRecord.student_id == anchor.student_id,
                models.StudentInstitutionRecord.linked_user_id == actor,
            )
            .order_by(models.StudentInstitutionRecord.created_at.desc())
        )
    ).all()
    return [await details(session, record) for record in records]


async def linked_record(session, actor, institution, record_id):
    link = await service.require_guardian_link(session, actor, institution, record_id)
    record = await repository.record(session, institution, record_id)
    if record is None:
        raise HTTPException(404, "Student unavailable")
    return await details(session, record, guardian=link, include_activities=True)
