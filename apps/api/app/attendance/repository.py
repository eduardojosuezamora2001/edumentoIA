import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.attendance.models import AttendanceEntry, ClassSession
from app.students.models import Enrollment


async def class_session(
    session: AsyncSession,
    institution_id: uuid.UUID,
    session_id: uuid.UUID,
    *,
    lock: bool = False,
) -> ClassSession | None:
    query = select(ClassSession).where(
        ClassSession.id == session_id,
        ClassSession.institution_id == institution_id,
    )
    return await session.scalar(query.with_for_update() if lock else query)


async def entry(
    session: AsyncSession,
    institution_id: uuid.UUID,
    entry_id: uuid.UUID,
    *,
    lock: bool = False,
) -> AttendanceEntry | None:
    query = select(AttendanceEntry).where(
        AttendanceEntry.id == entry_id,
        AttendanceEntry.institution_id == institution_id,
    )
    return await session.scalar(query.with_for_update() if lock else query)


async def enrollment(
    session: AsyncSession, institution_id: uuid.UUID, enrollment_id: uuid.UUID
) -> Enrollment | None:
    return await session.scalar(
        select(Enrollment).where(
            Enrollment.id == enrollment_id,
            Enrollment.institution_id == institution_id,
        )
    )
