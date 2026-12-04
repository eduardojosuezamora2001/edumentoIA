import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import AwareDatetime
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.identity_access.auth import CurrentUser, current_user
from app.reports import schemas, service

router = APIRouter(prefix="/api/v1/institutions/{institution_id}", tags=["reports"])
Session = Annotated[AsyncSession, Depends(get_session)]
User = Annotated[CurrentUser, Depends(current_user)]


@router.get("/students/{record_id}/history", response_model=schemas.StudentHistory)
async def student_history(
    institution_id: uuid.UUID, record_id: uuid.UUID, session: Session, user: User
):
    return await service.student_history(session, user.id, institution_id, record_id)


@router.get("/groups/{group_id}/academic-report", response_model=schemas.GroupReport)
async def group_report(
    institution_id: uuid.UUID, group_id: uuid.UUID, session: Session, user: User
):
    return await service.group_report(session, user.id, institution_id, group_id)


@router.get("/periods/{period_id}/academic-report", response_model=schemas.PeriodReport)
async def period_report(
    institution_id: uuid.UUID,
    period_id: uuid.UUID,
    session: Session,
    user: User,
    program_id: uuid.UUID | None = None,
    level_id: uuid.UUID | None = None,
    group_id: uuid.UUID | None = None,
    cycle_id: uuid.UUID | None = None,
    section_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    teacher_id: uuid.UUID | None = None,
    edition_id: uuid.UUID | None = None,
    as_of: AwareDatetime | None = None,
):
    return await service.period_report(
        session,
        user.id,
        institution_id,
        period_id,
        program_id=program_id,
        level_id=level_id,
        group_id=group_id,
        cycle_id=cycle_id,
        section_id=section_id,
        subject_id=subject_id,
        teacher_id=teacher_id,
        edition_id=edition_id,
        as_of=as_of,
    )
