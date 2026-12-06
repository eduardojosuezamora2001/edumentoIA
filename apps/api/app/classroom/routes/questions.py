import uuid
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.classroom import models as m
from app.classroom import schemas as s
from app.classroom import service
from app.classroom.policies import group_access
from app.classroom.routes.dependencies import Offset, Session, User

router = APIRouter()


@router.post(
    "/classrooms/{group_id}/question-generations",
    status_code=202,
    response_model=s.GenerationOut,
)
async def generate_questions(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    data: s.GenerationIn,
    session: Session,
    user: User,
):
    from app.classroom import generation

    job = await generation.create(session, user.id, institution_id, group_id, data)
    return s.GenerationOut.model_validate(job, from_attributes=True)


@router.get(
    "/classrooms/{group_id}/question-generations/{job_id}",
    response_model=s.GenerationOut,
)
async def generation_status(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    job_id: uuid.UUID,
    session: Session,
    user: User,
):
    from app.classroom import generation

    job = await generation.read(session, user.id, institution_id, group_id, job_id)
    return s.GenerationOut.model_validate(job, from_attributes=True)


@router.get("/classrooms/{group_id}/questions", response_model=list[s.QuestionOut])
async def questions(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    session: Session,
    user: User,
    limit: Annotated[int, Query(ge=1, le=101)] = 30,
    offset: Offset = 0,
    search: Annotated[str | None, Query(max_length=200)] = None,
    approved_only: bool = False,
    ids: Annotated[list[uuid.UUID] | None, Query(max_length=100)] = None,
):
    await group_access(session, user.id, institution_id, group_id, write=True)
    query = select(m.Question).where(
        m.Question.institution_id == institution_id, m.Question.author_id == user.id
    )
    if ids is not None:
        query = query.where(m.Question.id.in_(ids))
    if approved_only:
        query = query.where(m.Question.content["state"].as_string() == "approved")
    if search and search.strip():
        query = query.where(
            m.Question.content["prompt"]
            .as_string()
            .icontains(search.strip(), autoescape=True)
        )
    query = query.order_by(m.Question.created_at.desc(), m.Question.id.desc())
    return (await session.scalars(query.limit(limit).offset(offset))).all()


@router.post(
    "/classrooms/{group_id}/questions", response_model=s.QuestionOut, status_code=201
)
async def question(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    data: s.QuestionIn,
    session: Session,
    user: User,
):
    return await service.question(session, user.id, institution_id, group_id, data)


@router.post(
    "/classrooms/{group_id}/questions/{question_id}/versions",
    response_model=s.QuestionOut,
    status_code=201,
)
async def question_version(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    question_id: uuid.UUID,
    data: s.QuestionIn,
    session: Session,
    user: User,
):
    return await service.question(
        session, user.id, institution_id, group_id, data, previous=question_id
    )
