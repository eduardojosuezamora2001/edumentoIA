import uuid
from collections.abc import Sequence

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.service import require_manager
from app.identity_access.models import now_utc
from app.students import repository
from app.students.models import ConductReport, StudentInstitutionRecord
from app.students.schemas import Category, ConductReportIn
from app.tenancy.repository import audit

POINTS: dict[Category, int] = {
    "very_minor": 5,
    "minor": 10,
    "serious": 20,
    "very_serious": 35,
    "critical": 50,
}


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
) -> ConductReport:
    async with session.begin():
        record = await scoped_record(
            session, actor, institution_id, record_id, lock=True
        )
        if record.status != "active":
            raise HTTPException(409, "An active student record is required")
        if data.occurred_at > now_utc():
            raise HTTPException(422, "An incident cannot be in the future")
        report = ConductReport(
            institution_id=institution_id,
            record_id=record_id,
            created_by=actor,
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
