import uuid
from datetime import date, datetime, time, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.dialects.postgresql import JSONB

from app.academic.models import Group, Offering, ProgramSubject
from app.classroom import models as m
from app.classroom import schemas as s
from app.classroom import service
from app.classroom.policies import group_access
from app.classroom.routes.dependencies import Offset, Session, User
from app.identity_access.policies import require_institution

router = APIRouter()


@router.get("/teacher-library/questions")
async def teacher_library_questions(
    institution_id: uuid.UUID,
    session: Session,
    user: User,
    subject_id: uuid.UUID | None = None,
    level_id: uuid.UUID | None = None,
    created_on: date | None = None,
    limit: Annotated[int, Query(ge=1, le=101)] = 21,
    offset: Offset = 0,
):
    await require_institution(session, user.id, institution_id, "classroom:teach")
    query = select(m.Question).where(
        m.Question.institution_id == institution_id, m.Question.author_id == user.id
    )
    if subject_id:
        query = query.where(
            m.Question.content["subject_id"].as_string() == str(subject_id)
        )
    if level_id:
        origin = m.Question.content["origin_level_id"].as_string()
        legacy_exam = (
            select(m.Activity.id)
            .join(Group, Group.id == m.Activity.group_id)
            .join(Offering, Offering.id == Group.offering_id)
            .join(ProgramSubject, ProgramSubject.id == Offering.program_subject_id)
            .where(
                m.Activity.institution_id == institution_id,
                m.Activity.content["kind"].as_string() == "exam",
                ProgramSubject.level_id == level_id,
                cast(m.Activity.content["questions"], JSONB).contains(
                    func.jsonb_build_array(
                        func.jsonb_build_object(
                            "question_id", cast(m.Question.id, String)
                        )
                    )
                ),
            )
            .correlate(m.Question)
            .exists()
        )
        query = query.where(
            or_(origin == str(level_id), origin.is_(None) & legacy_exam)
        )
    if created_on:
        start = datetime.combine(created_on, time.min, timezone(timedelta(hours=-6)))
        query = query.where(
            m.Question.created_at >= start,
            m.Question.created_at < start + timedelta(days=1),
        )
    query = query.order_by(m.Question.created_at.desc(), m.Question.id.desc())
    return [
        {
            "id": row.id,
            "subject_id": row.content["subject_id"],
            "level_id": row.content.get("origin_level_id"),
            "title": row.content["prompt"],
            "date": row.created_at,
        }
        for row in (await session.scalars(query.limit(limit).offset(offset))).all()
    ]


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
