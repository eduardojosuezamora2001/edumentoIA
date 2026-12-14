import uuid

from sqlalchemy import extract, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.models import (
    Group,
    Level,
    Offering,
    Period,
    ProgramSubject,
    Section,
    SectionGroup,
    Subject,
)
from app.classroom import models
from app.identity_access.models import Profile
from app.tenancy.models import Institution


async def teacher_activities(session, institution, actor, limit, offset, year=None, grade=None):
    activity = models.Activity
    filters = []
    if year is not None:
        filters.append(extract("year", Period.starts_on) == year)
    if grade is not None:
        filters.append(Level.position == grade)
    return (
        (
            await session.execute(
                select(
                    activity.id,
                    activity.status,
                    activity.content["title"].as_string().label("title"),
                    activity.content["kind"].as_string().label("kind"),
                    activity.group_id,
                    Subject.name.label("subject_name"),
                    ProgramSubject.subject_id,
                    ProgramSubject.level_id,
                    Level.name.label("level_name"),
                    Period.starts_on,
                    activity.content["instructions"].as_string().label("instructions"),
                    activity.content["description"].as_string().label("description"),
                )
                .join(Institution, Institution.id == activity.institution_id)
                .join(Group, Group.id == activity.group_id)
                .join(Offering, Offering.id == Group.offering_id)
                .join(Period, Period.id == Offering.period_id)
                .join(ProgramSubject, ProgramSubject.id == Offering.program_subject_id)
                .join(Subject, Subject.id == ProgramSubject.subject_id)
                .outerjoin(Level, Level.id == ProgramSubject.level_id)
                .where(
                    activity.institution_id == institution,
                    Institution.status == "active",
                    activity.author_id == actor,
                    activity.content["_reuse_root"].as_string().is_(None),
                    *filters,
                )
                .order_by(activity.created_at.desc(), activity.id.desc())
                .limit(limit)
                .offset(offset)
            )
        )
        .mappings()
        .all()
    )


async def group_curricula(session, institution, group_ids):
    rows = await session.execute(
        select(Group.id, ProgramSubject.subject_id, ProgramSubject.level_id)
        .join(Offering, Offering.id == Group.offering_id)
        .join(ProgramSubject, ProgramSubject.id == Offering.program_subject_id)
        .where(Group.institution_id == institution, Group.id.in_(group_ids))
    )
    return {group_id: (subject_id, level_id) for group_id, subject_id, level_id in rows}


async def exam_document_metadata(session: AsyncSession, activity: models.Activity):
    institution = activity.institution_id
    row = (
        (
            await session.execute(
                select(
                    Institution.name.label("institution"),
                    Subject.name.label("subject"),
                    Profile.display_name.label("teacher"),
                    Period.name.label("period"),
                    Level.name.label("level"),
                    Group.code.label("group_code"),
                )
                .select_from(Group)
                .join(Institution, Institution.id == Group.institution_id)
                .join(
                    Offering,
                    (Offering.id == Group.offering_id)
                    & (Offering.institution_id == institution),
                )
                .join(
                    ProgramSubject,
                    (ProgramSubject.id == Offering.program_subject_id)
                    & (ProgramSubject.institution_id == institution),
                )
                .join(
                    Subject,
                    (Subject.id == ProgramSubject.subject_id)
                    & (Subject.institution_id == institution),
                )
                .join(
                    Period,
                    (Period.id == Offering.period_id)
                    & (Period.institution_id == institution),
                )
                .outerjoin(
                    Level,
                    (Level.id == ProgramSubject.level_id)
                    & (Level.institution_id == institution),
                )
                .outerjoin(Profile, Profile.id == activity.author_id)
                .where(
                    Group.id == activity.group_id, Group.institution_id == institution
                )
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        return None
    sections = (
        await session.scalars(
            select(Section.code)
            .join(SectionGroup, SectionGroup.section_id == Section.id)
            .where(
                Section.institution_id == institution,
                SectionGroup.institution_id == institution,
                SectionGroup.group_id == activity.group_id,
            )
            .order_by(Section.code)
        )
    ).all()
    return {**row, "section": ", ".join(sections) or row["group_code"]}


async def generation_job(session, institution, group, actor, job_id, *, lock=False):
    query = select(models.GenerationJob).where(
        models.GenerationJob.id == job_id,
        models.GenerationJob.institution_id == institution,
        models.GenerationJob.group_id == group,
        models.GenerationJob.owner_id == actor,
    )
    if lock:
        query = query.with_for_update()
    return await session.scalar(query)


async def scoped(
    session: AsyncSession,
    model,
    institution_id: uuid.UUID,
    item_id: uuid.UUID,
    *,
    lock=False,
):
    query = select(model).where(
        model.id == item_id, model.institution_id == institution_id
    )
    if lock:
        query = query.with_for_update()
    return await session.scalar(query)


async def attempts(
    session: AsyncSession, activity_id: uuid.UUID, student_id: uuid.UUID
):
    return (
        await session.scalars(
            select(models.Attempt)
            .where(
                models.Attempt.activity_id == activity_id,
                models.Attempt.student_id == student_id,
            )
            .order_by(models.Attempt.number)
        )
    ).all()


async def activity_list(
    session: AsyncSession,
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    teacher: bool,
    limit: int,
    offset: int,
    *,
    graded_only: bool = False,
):
    query = select(models.Activity).where(
        models.Activity.institution_id == institution_id,
        models.Activity.group_id == group_id,
    )
    if not teacher:
        query = query.where(models.Activity.status != "draft")
    if graded_only:
        query = query.where(
            models.Activity.content["kind"]
            .as_string()
            .in_(("exam", "quiz", "assignment", "project"))
        )
    return (
        await session.scalars(
            query.order_by(models.Activity.created_at.desc(), models.Activity.id)
            .limit(limit)
            .offset(offset)
        )
    ).all()


async def activity_summaries(
    session: AsyncSession,
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    teacher: bool,
    limit: int,
):
    activity = models.Activity
    query = select(
        activity.id,
        activity.status,
        activity.content["title"].as_string().label("title"),
        activity.content["kind"].as_string().label("kind"),
    ).where(activity.institution_id == institution_id, activity.group_id == group_id)
    if not teacher:
        query = query.where(activity.status != "draft")
    return (
        (
            await session.execute(
                query.order_by(activity.created_at.desc(), activity.id).limit(limit)
            )
        )
        .mappings()
        .all()
    )
