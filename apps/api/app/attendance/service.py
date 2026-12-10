import uuid
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.models import Group, Offering, Period
from app.academic.service import require_manager
from app.attendance import models, repository, schemas
from app.classroom.policies import group_access
from app.identity_access.models import now_utc
from app.tenancy.repository import audit


async def staff_group_access(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    group_id: uuid.UUID,
    *,
    write: bool = False,
) -> Group:
    group = await session.scalar(
        select(Group).where(Group.id == group_id, Group.institution_id == institution)
    )
    if group is None:
        raise HTTPException(404, "Group unavailable")
    try:
        await require_manager(session, actor, institution)
    except HTTPException as error:
        if error.status_code != 403:
            raise
        if not await group_access(session, actor, institution, group_id, write=write):
            raise HTTPException(403, "Teaching assignment required") from None
    if write:
        group = await session.scalar(
            select(Group)
            .where(Group.id == group_id, Group.institution_id == institution)
            .with_for_update()
        )
        if group is None:
            raise HTTPException(404, "Group unavailable")
        if group.status != "active":
            raise HTTPException(409, "Active group required")
        offering = await session.get(Offering, group.offering_id)
        period = await session.get(Period, offering.period_id) if offering else None
        if (
            offering is None
            or offering.status != "active"
            or period is None
            or period.status != "active"
        ):
            raise HTTPException(409, "Active offering and period required")
    return group


async def create_class_session(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    group_id: uuid.UUID,
    data: schemas.ClassSessionIn,
) -> models.ClassSession:
    async with session.begin():
        group = await staff_group_access(
            session, actor, institution, group_id, write=True
        )
        offering = await session.get(Offering, group.offering_id)
        if offering is None:
            raise HTTPException(409, "Offering unavailable")
        period = await session.get(Period, offering.period_id)
        if period is None:
            raise HTTPException(409, "Period unavailable")
        occurs_on = (
            data.occurs_on
            or now_utc().astimezone(ZoneInfo("America/Costa_Rica")).date()
        )
        if not period.starts_on <= occurs_on <= period.ends_on:
            raise HTTPException(422, "Session date outside academic period")
        # Lock the group so concurrent requests cannot create duplicate labels.
        await session.scalar(
            select(Group.id).where(Group.id == group_id).with_for_update()
        )
        duplicate = await session.scalar(
            select(models.ClassSession.id).where(
                models.ClassSession.group_id == group_id,
                models.ClassSession.occurs_on == occurs_on,
                models.ClassSession.label == data.label,
            )
        )
        if duplicate:
            raise HTTPException(409, "Class session already exists")
        item = models.ClassSession(
            institution_id=institution,
            group_id=group_id,
            occurs_on=occurs_on,
            label=data.label,
            created_by=actor,
        )
        session.add(item)
        await session.flush()
        audit(
            session,
            actor,
            "attendance.session_created",
            institution_id=institution,
            target_id=item.id,
        )
    return item


async def record_attendance(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    session_id: uuid.UUID,
    data: schemas.AttendanceIn,
) -> models.AttendanceEntry:
    async with session.begin():
        class_session = await repository.class_session(
            session, institution, session_id, lock=True
        )
        if class_session is None:
            raise HTTPException(404, "Class session unavailable")
        await staff_group_access(
            session, actor, institution, class_session.group_id, write=True
        )
        enrollment = await repository.enrollment(
            session, institution, data.enrollment_id
        )
        if (
            enrollment is None
            or enrollment.group_id != class_session.group_id
            or enrollment.status != "active"
            or enrollment.started_at.date() > class_session.occurs_on
        ):
            raise HTTPException(422, "Active enrollment required for this session")
        duplicate = await session.scalar(
            select(models.AttendanceEntry.id).where(
                models.AttendanceEntry.session_id == session_id,
                models.AttendanceEntry.enrollment_id == enrollment.id,
            )
        )
        if duplicate:
            raise HTTPException(409, "Attendance already recorded; use a correction")
        item = models.AttendanceEntry(
            institution_id=institution,
            group_id=class_session.group_id,
            session_id=session_id,
            enrollment_id=enrollment.id,
            status=data.status,
            observation=data.observation,
            recorded_by=actor,
        )
        session.add(item)
        await session.flush()
        audit(
            session,
            actor,
            "attendance.recorded",
            institution_id=institution,
            target_id=item.id,
        )
    return item


async def correct_attendance(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    entry_id: uuid.UUID,
    data: schemas.AttendanceCorrectionIn,
) -> models.AttendanceEntry:
    async with session.begin():
        item = await repository.entry(session, institution, entry_id, lock=True)
        if item is None:
            raise HTTPException(404, "Attendance unavailable")
        await staff_group_access(session, actor, institution, item.group_id, write=True)
        if item.status == data.status and item.observation == data.observation:
            raise HTTPException(409, "No change to record")
        revision = models.AttendanceRevision(
            institution_id=institution,
            entry_id=item.id,
            old_status=item.status,
            new_status=data.status,
            old_observation=item.observation,
            new_observation=data.observation,
            reason=data.reason,
            changed_by=actor,
        )
        session.add(revision)
        item.status = data.status
        item.observation = data.observation
        await session.flush()
        audit(
            session,
            actor,
            "attendance.corrected",
            institution_id=institution,
            target_id=item.id,
        )
    return item


async def submit_justification(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    entry_id: uuid.UUID,
    data: schemas.JustificationIn,
) -> models.AttendanceJustification:
    async with session.begin():
        item = await repository.entry(session, institution, entry_id, lock=True)
        if item is None:
            raise HTTPException(404, "Attendance unavailable")
        await staff_group_access(session, actor, institution, item.group_id)
        if item.status == "present":
            raise HTTPException(422, "Present attendance does not need justification")
        existing = await session.scalar(
            select(models.AttendanceJustification.id).where(
                models.AttendanceJustification.entry_id == item.id
            )
        )
        if existing:
            raise HTTPException(409, "Justification already submitted")
        justification = models.AttendanceJustification(
            institution_id=institution,
            entry_id=item.id,
            reason=data.reason,
            submitted_by=actor,
        )
        session.add(justification)
        await session.flush()
        audit(
            session,
            actor,
            "attendance.justification_submitted",
            institution_id=institution,
            target_id=justification.id,
        )
    return justification


async def decide_justification(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    entry_id: uuid.UUID,
    data: schemas.JustificationDecisionIn,
) -> models.AttendanceJustification:
    async with session.begin():
        await require_manager(session, actor, institution)
        item = await repository.entry(session, institution, entry_id)
        if item is None:
            raise HTTPException(404, "Attendance unavailable")
        justification = await session.scalar(
            select(models.AttendanceJustification)
            .where(
                models.AttendanceJustification.entry_id == entry_id,
                models.AttendanceJustification.institution_id == institution,
            )
            .with_for_update()
        )
        if justification is None:
            raise HTTPException(404, "Justification unavailable")
        if justification.status != "submitted":
            raise HTTPException(409, "Justification already decided")
        if justification.submitted_by == actor:
            raise HTTPException(403, "A different administrator must decide")
        justification.status = data.status
        justification.decision_reason = data.reason
        justification.decided_by = actor
        justification.decided_at = now_utc()
        audit(
            session,
            actor,
            "attendance.justification_decided",
            institution_id=institution,
            target_id=justification.id,
        )
    return justification


async def group_summary(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    group_id: uuid.UUID,
) -> schemas.AttendanceSummaryOut:
    await staff_group_access(session, actor, institution, group_id)
    sessions = await session.scalar(
        select(func.count(models.ClassSession.id)).where(
            models.ClassSession.institution_id == institution,
            models.ClassSession.group_id == group_id,
        )
    )
    rows = (
        await session.execute(
            select(models.AttendanceEntry.status, func.count(models.AttendanceEntry.id))
            .where(
                models.AttendanceEntry.institution_id == institution,
                models.AttendanceEntry.group_id == group_id,
            )
            .group_by(models.AttendanceEntry.status)
        )
    ).all()
    counts = dict(rows)
    justified = await session.scalar(
        select(func.count(models.AttendanceJustification.id))
        .join(
            models.AttendanceEntry,
            models.AttendanceEntry.id == models.AttendanceJustification.entry_id,
        )
        .where(
            models.AttendanceEntry.institution_id == institution,
            models.AttendanceEntry.group_id == group_id,
            models.AttendanceJustification.status == "accepted",
        )
    )
    return schemas.AttendanceSummaryOut(
        group_id=group_id,
        sessions=sessions or 0,
        present=counts.get("present", 0),
        absent=counts.get("absent", 0),
        late=counts.get("late", 0),
        justified=justified or 0,
    )
