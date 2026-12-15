from decimal import Decimal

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
from app.classroom.grading import attempt_questions
from app.classroom.models import Activity, Attempt, Submission
from app.classroom.service import visible_result_points
from app.identity_access.models import InstitutionMembership, Profile
from app.students import models, repository, schemas, service
from app.tenancy.models import Institution


async def assessment_grades(
    session, record, group_ids
) -> list[schemas.AssessmentGradeOut]:
    if not record.linked_user_id or not group_ids:
        return []
    rows = await session.execute(
        select(
            Activity.id,
            Activity.group_id,
            Activity.content,
            Attempt.number,
            Attempt.status,
            Attempt.grades,
        )
        .join(
            Activity,
            and_(
                Activity.id == Attempt.activity_id,
                Activity.institution_id == Attempt.institution_id,
            ),
        )
        .where(
            Attempt.institution_id == record.institution_id,
            Attempt.student_id == record.linked_user_id,
            Attempt.status.in_(("graded", "released")),
            Activity.status.in_(("published", "closed")),
            Activity.group_id.in_(group_ids),
        )
        .order_by(Attempt.submitted_at.desc().nulls_last(), Attempt.id)
    )
    results: dict = {}
    for activity_id, group_id, content, number, status, grades in rows:
        previous = results.get(activity_id)
        if previous is not None and previous.attempt_number >= number:
            continue
        score = visible_result_points(status, content, grades)
        if score is not None:
            results[activity_id] = schemas.AssessmentGradeOut(
                activity_id=activity_id,
                activity_title=content["title"],
                kind=content.get("kind", ""),
                group_id=group_id,
                attempt_number=number,
                points=score,
                max_points=Decimal(content["points"]),
            )
    return list(results.values())


async def guardian_activity_review(
    session, actor, institution, record_id, activity_id, attempt_number
) -> schemas.GuardianActivityReviewOut:
    await service.require_guardian_link(
        session, actor, institution, record_id, grades=True
    )
    record = await repository.record(session, institution, record_id)
    if not record or not record.linked_user_id:
        raise HTTPException(404, "Student response unavailable")
    enrolled = (
        select(models.Enrollment.id)
        .where(
            models.Enrollment.institution_id == institution,
            models.Enrollment.record_id == record_id,
            models.Enrollment.group_id == Activity.group_id,
        )
        .exists()
    )
    activity = await session.scalar(
        select(Activity).where(
            Activity.id == activity_id,
            Activity.institution_id == institution,
            Activity.status.in_(("published", "closed")),
            enrolled,
        )
    )
    if not activity:
        raise HTTPException(404, "Student response unavailable")
    if attempt_number is not None:
        attempt = await session.scalar(
            select(Attempt).where(
                Attempt.institution_id == institution,
                Attempt.activity_id == activity_id,
                Attempt.student_id == record.linked_user_id,
                Attempt.number == attempt_number,
            )
        )
        if (
            not attempt
            or visible_result_points(attempt.status, activity.content, attempt.grades)
            is None
        ):
            raise HTTPException(404, "Student response unavailable")
        questions = attempt_questions(
            activity.content["snapshots"],
            attempt.id,
            shuffle_within_sections=activity.content["kind"] == "quiz",
        )
        answers = [
            schemas.GuardianAnswerOut(
                id=question["id"],
                prompt=question["prompt"],
                kind=question["kind"],
                options=question["options"],
                left=question.get("left"),
                right=question.get("right"),
                answer=attempt.answers.get(question["id"]),
                earned_points=attempt.grades[question["id"]]["points"],
                feedback=attempt.grades[question["id"]].get("feedback"),
                max_points=question["points"],
            )
            for question in questions
        ]
        return schemas.GuardianActivityReviewOut(answers=answers)

    if activity.content.get("kind") not in ("assignment", "project"):
        raise HTTPException(404, "Student response unavailable")
    grades = await service.grades_for_record(session, institution, record_id)
    if not any(grade.activity_id == activity_id for grade in grades):
        raise HTTPException(404, "Student response unavailable")
    submission = await session.scalar(
        select(Submission).where(
            Submission.institution_id == institution,
            Submission.activity_id == activity_id,
            Submission.owner_id == record.linked_user_id,
        )
    )
    return schemas.GuardianActivityReviewOut(
        submission_text=submission.content.get("text") if submission else None
    )


async def details(
    session, record, *, guardian=None, include_activities=False, own=False
):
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
    section_history = []
    if own:
        memberships = await session.execute(
            select(models.SectionMembership, Section, Period)
            .join(Section, Section.id == models.SectionMembership.section_id)
            .join(Period, Period.id == models.SectionMembership.period_id)
            .where(
                models.SectionMembership.record_id == record.id,
                models.SectionMembership.institution_id == institution,
                Section.institution_id == institution,
                Period.institution_id == institution,
            )
            .order_by(Period.starts_on.desc(), models.SectionMembership.started_at.desc())
        )
        section_history = [
            schemas.AcademicSectionHistoryOut(
                id=membership.id, section_id=section.id, code=section.code,
                period=period.name, year=period.starts_on.year,
                started_at=membership.started_at, ended_at=membership.ended_at,
            )
            for membership, section, period in memberships
        ]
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
    reports = await repository.conduct_reports(session, institution, record.id, None, 0)
    issuer_names = (
        dict((await session.execute(
            select(Profile.id, Profile.display_name).where(
                Profile.id.in_({item.created_by for item in reports})
            )
        )).tuples().all())
        if reports else {}
    )
    return schemas.AcademicRecordOut(
        record_id=record.id,
        institution_id=institution,
        institution_name=tenant.name,
        student_name=record.display_name,
        current_sections=current_sections,
        section_history=section_history,
        enrollments=[
            schemas.AcademicEnrollmentOut(
                enrollment_id=item.id if own else None,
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
        assessment_grades=await assessment_grades(
            session, record, {item.group_id for item, *_ in rows}
        )
        if own or (guardian is not None and guardian.can_view_grades)
        else [],
        conduct=[
            schemas.ConductReportOut.model_validate(item).model_copy(
                update={"issuer_name": issuer_names.get(item.created_by)}
            )
            for item in reports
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
    return [await details(session, record, own=True) for record in records]


async def linked_record(session, actor, institution, record_id):
    link = await service.require_guardian_link(session, actor, institution, record_id)
    record = await repository.record(session, institution, record_id)
    if record is None:
        raise HTTPException(404, "Student unavailable")
    return await details(session, record, guardian=link, include_activities=True)
