import uuid

from fastapi import APIRouter
from sqlalchemy import select

from app.classroom import models as m
from app.classroom import schemas as s
from app.classroom import service
from app.classroom.policies import group_access
from app.classroom.routes.dependencies import Session, User

router = APIRouter()


@router.post("/activities/{activity_id}/attempts", response_model=s.AttemptOut)
async def start_attempt(
    institution_id: uuid.UUID, activity_id: uuid.UUID, session: Session, user: User
):
    return await service.start(session, user.id, institution_id, activity_id)


@router.get("/activities/{activity_id}/attempts")
async def attempts(
    institution_id: uuid.UUID, activity_id: uuid.UUID, session: Session, user: User
):
    activity = await service.required(session, m.Activity, institution_id, activity_id)
    teacher = await group_access(session, user.id, institution_id, activity.group_id)
    query = (
        select(m.Attempt.id, m.Attempt.student_id, m.Attempt.number, m.Attempt.status)
        .where(
            m.Attempt.activity_id == activity_id,
            m.Attempt.institution_id == institution_id,
        )
        .order_by(m.Attempt.started_at)
        .limit(100)
    )
    if not teacher:
        query = query.where(m.Attempt.student_id == user.id)
    return [
        {
            "id": item.id,
            "student_id": item.student_id,
            "number": item.number,
            "status": item.status,
        }
        for item in (await session.execute(query)).all()
    ]


@router.get("/attempts/{attempt_id}", response_model=s.AttemptOut)
async def attempt(
    institution_id: uuid.UUID, attempt_id: uuid.UUID, session: Session, user: User
):
    return await service.read_attempt(session, user.id, institution_id, attempt_id)


@router.put("/attempts/{attempt_id}/answers", response_model=s.AttemptOut)
async def autosave(
    institution_id: uuid.UUID,
    attempt_id: uuid.UUID,
    data: s.AnswersIn,
    session: Session,
    user: User,
):
    return await service.save(session, user.id, institution_id, attempt_id, data)


@router.post("/attempts/{attempt_id}/submit", response_model=s.AttemptOut)
async def submit(
    institution_id: uuid.UUID,
    attempt_id: uuid.UUID,
    data: s.AnswersIn,
    session: Session,
    user: User,
):
    return await service.save(
        session, user.id, institution_id, attempt_id, data, submit=True
    )


@router.put("/attempts/{attempt_id}/grades", response_model=s.AttemptOut)
async def grade(
    institution_id: uuid.UUID,
    attempt_id: uuid.UUID,
    data: s.GradeIn,
    session: Session,
    user: User,
):
    return await service.grade(session, user.id, institution_id, attempt_id, data)


@router.post("/attempts/{attempt_id}/release", response_model=s.AttemptOut)
async def release(
    institution_id: uuid.UUID, attempt_id: uuid.UUID, session: Session, user: User
):
    return await service.release(session, user.id, institution_id, attempt_id)
