import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.attendance import models, repository, schemas, service
from app.core.database import get_session
from app.identity_access.auth import CurrentUser, current_user
from app.students.models import Enrollment, StudentInstitutionRecord

router = APIRouter(prefix="/api/v1/institutions/{institution_id}", tags=["attendance"])
Session = Annotated[AsyncSession, Depends(get_session)]
User = Annotated[CurrentUser, Depends(current_user)]


@router.post(
    "/groups/{group_id}/sessions",
    response_model=schemas.ClassSessionOut,
    status_code=201,
)
async def create_session(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    data: schemas.ClassSessionIn,
    session: Session,
    user: User,
):
    return await service.create_class_session(
        session, user.id, institution_id, group_id, data
    )


@router.get("/groups/{group_id}/sessions", response_model=list[schemas.ClassSessionOut])
async def list_sessions(
    institution_id: uuid.UUID, group_id: uuid.UUID, session: Session, user: User
):
    await service.staff_group_access(session, user.id, institution_id, group_id)
    return (
        await session.scalars(
            select(models.ClassSession)
            .where(
                models.ClassSession.institution_id == institution_id,
                models.ClassSession.group_id == group_id,
            )
            .order_by(models.ClassSession.occurs_on.desc(), models.ClassSession.label)
        )
    ).all()


@router.get(
    "/groups/{group_id}/attendance/summary", response_model=schemas.AttendanceSummaryOut
)
async def group_summary(
    institution_id: uuid.UUID, group_id: uuid.UUID, session: Session, user: User
):
    return await service.group_summary(session, user.id, institution_id, group_id)


@router.get("/groups/{group_id}/roster", response_model=list[schemas.RosterEntryOut])
async def group_roster(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    session: Session,
    user: User,
    session_id: uuid.UUID | None = None,
):
    await service.staff_group_access(session, user.id, institution_id, group_id)
    if session_id:
        requested = await repository.class_session(session, institution_id, session_id)
        if requested is None or requested.group_id != group_id:
            raise HTTPException(404, "Class session unavailable")
    historical = (
        select(models.AttendanceEntry.id)
        .where(
            models.AttendanceEntry.session_id == session_id,
            models.AttendanceEntry.enrollment_id == Enrollment.id,
            models.AttendanceEntry.institution_id == institution_id,
        )
        .exists()
    )
    rows = (
        await session.execute(
            select(
                Enrollment.id,
                Enrollment.record_id,
                StudentInstitutionRecord.display_name,
            )
            .join(
                StudentInstitutionRecord,
                StudentInstitutionRecord.id == Enrollment.record_id,
            )
            .where(
                Enrollment.institution_id == institution_id,
                Enrollment.group_id == group_id,
                or_(Enrollment.status == "active", historical)
                if session_id
                else Enrollment.status == "active",
                StudentInstitutionRecord.institution_id == institution_id,
            )
            .order_by(
                StudentInstitutionRecord.display_name,
                Enrollment.id,
            )
        )
    ).all()
    return [
        schemas.RosterEntryOut(
            enrollment_id=enrollment_id,
            record_id=record_id,
            display_name=display_name,
        )
        for enrollment_id, record_id, display_name in rows
    ]


@router.get(
    "/sessions/{session_id}/attendance", response_model=list[schemas.AttendanceOut]
)
async def list_attendance(
    institution_id: uuid.UUID, session_id: uuid.UUID, session: Session, user: User
):
    class_session = await repository.class_session(session, institution_id, session_id)
    if class_session is None:
        raise HTTPException(404, "Class session unavailable")
    await service.staff_group_access(
        session, user.id, institution_id, class_session.group_id
    )
    return (
        await session.scalars(
            select(models.AttendanceEntry)
            .where(
                models.AttendanceEntry.institution_id == institution_id,
                models.AttendanceEntry.session_id == session_id,
            )
            .order_by(models.AttendanceEntry.recorded_at, models.AttendanceEntry.id)
        )
    ).all()


@router.post(
    "/sessions/{session_id}/attendance",
    response_model=schemas.AttendanceOut,
    status_code=201,
)
async def record_attendance(
    institution_id: uuid.UUID,
    session_id: uuid.UUID,
    data: schemas.AttendanceIn,
    session: Session,
    user: User,
):
    return await service.record_attendance(
        session, user.id, institution_id, session_id, data
    )


@router.patch("/attendance/{entry_id}", response_model=schemas.AttendanceOut)
async def correct_attendance(
    institution_id: uuid.UUID,
    entry_id: uuid.UUID,
    data: schemas.AttendanceCorrectionIn,
    session: Session,
    user: User,
):
    return await service.correct_attendance(
        session, user.id, institution_id, entry_id, data
    )


@router.get(
    "/attendance/{entry_id}/revisions",
    response_model=list[schemas.AttendanceRevisionOut],
)
async def list_revisions(
    institution_id: uuid.UUID, entry_id: uuid.UUID, session: Session, user: User
):
    entry = await repository.entry(session, institution_id, entry_id)
    if entry is None:
        raise HTTPException(404, "Attendance unavailable")
    await service.staff_group_access(session, user.id, institution_id, entry.group_id)
    return (
        await session.scalars(
            select(models.AttendanceRevision)
            .where(
                models.AttendanceRevision.institution_id == institution_id,
                models.AttendanceRevision.entry_id == entry_id,
            )
            .order_by(models.AttendanceRevision.changed_at)
        )
    ).all()


@router.post(
    "/attendance/{entry_id}/justification",
    response_model=schemas.JustificationOut,
    status_code=201,
)
async def submit_justification(
    institution_id: uuid.UUID,
    entry_id: uuid.UUID,
    data: schemas.JustificationIn,
    session: Session,
    user: User,
):
    return await service.submit_justification(
        session, user.id, institution_id, entry_id, data
    )


@router.get(
    "/attendance/{entry_id}/justification", response_model=schemas.JustificationOut
)
async def read_justification(
    institution_id: uuid.UUID, entry_id: uuid.UUID, session: Session, user: User
):
    entry = await repository.entry(session, institution_id, entry_id)
    if entry is None:
        raise HTTPException(404, "Attendance unavailable")
    await service.staff_group_access(session, user.id, institution_id, entry.group_id)
    justification = await session.scalar(
        select(models.AttendanceJustification).where(
            models.AttendanceJustification.institution_id == institution_id,
            models.AttendanceJustification.entry_id == entry_id,
        )
    )
    if justification is None:
        raise HTTPException(404, "Justification unavailable")
    return justification


@router.post(
    "/attendance/{entry_id}/justification/decision",
    response_model=schemas.JustificationOut,
)
async def decide_justification(
    institution_id: uuid.UUID,
    entry_id: uuid.UUID,
    data: schemas.JustificationDecisionIn,
    session: Session,
    user: User,
):
    return await service.decide_justification(
        session, user.id, institution_id, entry_id, data
    )
