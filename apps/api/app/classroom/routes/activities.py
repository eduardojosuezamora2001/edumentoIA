import uuid
from decimal import Decimal

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.attendance.models import ClassSession
from app.attendance.schemas import ClassSessionOut
from app.classroom import models as m
from app.classroom import repository as repo
from app.classroom import schemas as s
from app.classroom import service
from app.classroom.policies import group_access
from app.classroom.routes.dependencies import Limit, Offset, Session, User
from app.gradebook.repository import published_activity_scores
from app.identity_access.policies import require_institution

router = APIRouter()


@router.get("/teacher-library/activities", response_model=list[s.TeacherActivityOut])
async def teacher_activities(
    institution_id: uuid.UUID,
    session: Session,
    user: User,
    limit: Limit = 21,
    offset: Offset = 0,
    year: int | None = None,
    grade: int | None = None,
):
    await require_institution(
        session, user.id, institution_id, "classroom:teach"
    )
    return await repo.teacher_activities(
        session, institution_id, user.id, limit, offset, year, grade
    )


@router.post("/activities/{activity_id}/reuse", response_model=list[s.ActivityOut])
async def reuse_activity(
    institution_id: uuid.UUID,
    activity_id: uuid.UUID,
    data: s.ReuseActivity,
    session: Session,
    user: User,
):
    copies = await service.reuse_activity(
        session, user.id, institution_id, activity_id, data
    )
    return [service.activity_view(item, True) for item in copies]


@router.get("/classrooms/{group_id}/sessions", response_model=list[ClassSessionOut])
async def classroom_sessions(
    institution_id: uuid.UUID, group_id: uuid.UUID, session: Session, user: User
):
    await group_access(session, user.id, institution_id, group_id)
    return (
        await session.scalars(
            select(ClassSession)
            .where(
                ClassSession.institution_id == institution_id,
                ClassSession.group_id == group_id,
            )
            .order_by(
                ClassSession.occurs_on.desc(), ClassSession.label, ClassSession.id
            )
        )
    ).all()


@router.get("/classrooms/{group_id}/activities", response_model=list[s.ActivityOut])
async def activities(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    session: Session,
    user: User,
    limit: Limit = 30,
    offset: Offset = 0,
    graded_only: bool = False,
):
    teacher = await group_access(session, user.id, institution_id, group_id)
    rows = await repo.activity_list(
        session,
        institution_id,
        group_id,
        teacher,
        limit,
        offset,
        graded_only=graded_only,
    )
    attempts: dict[uuid.UUID, s.StudentAttemptSummary] = {}
    grades: dict[uuid.UUID, s.StudentResultSummary] = {}
    published: dict[uuid.UUID, s.StudentActivityScore] = {}
    if rows and not teacher:
        by_id = {activity.id: activity for activity in rows}
        result = await session.execute(
            select(
                m.Attempt.activity_id,
                m.Attempt.number,
                m.Attempt.status,
                m.Attempt.grades,
            )
            .where(
                m.Attempt.institution_id == institution_id,
                m.Attempt.student_id == user.id,
                m.Attempt.activity_id.in_(by_id),
            )
            .order_by(m.Attempt.activity_id, m.Attempt.number.desc())
        )
        for activity_id, number, status, question_grades in result:
            if activity_id not in attempts:
                attempts[activity_id] = s.StudentAttemptSummary(
                    number=number, status=status
                )
            if activity_id in grades:
                continue
            content = by_id[activity_id].content
            score = service.visible_result_points(status, content, question_grades)
            if score is not None:
                grades[activity_id] = s.StudentResultSummary(
                    number=number,
                    earned_points=score,
                    total_points=Decimal(content["points"]),
                )
    if rows and not teacher and graded_only:
        published = {
            activity_id: s.StudentActivityScore(
                earned_points=points, total_points=maximum
            )
            for activity_id, (points, maximum) in (
                await published_activity_scores(
                    session, institution_id, group_id, user.id, by_id.keys()
                )
            ).items()
        }
    return [
        {
            **service.activity_view(item, teacher),
            "student_attempt": attempts.get(item.id),
            "student_result": grades.get(item.id),
            "student_grade": published.get(item.id),
        }
        for item in rows
    ]


@router.get(
    "/classrooms/{group_id}/activity-summaries",
    response_model=list[s.ActivitySummaryOut],
)
async def activity_summaries(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    session: Session,
    user: User,
    limit: Limit = 100,
):
    teacher = await group_access(session, user.id, institution_id, group_id)
    return await repo.activity_summaries(
        session, institution_id, group_id, teacher, limit
    )


@router.post(
    "/classrooms/{group_id}/activities", response_model=s.ActivityOut, status_code=201
)
async def create_activity(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    data: s.ActivityIn,
    session: Session,
    user: User,
    publish_now: bool = False,
    generation_id: uuid.UUID | None = None,
):
    item = await service.create_activity(
        session,
        user.id,
        institution_id,
        group_id,
        data,
        publish_now,
        generation_id=generation_id,
    )
    return service.activity_view(item, True)


@router.get("/activities/{activity_id}", response_model=s.ActivityOut)
async def get_activity(
    institution_id: uuid.UUID, activity_id: uuid.UUID, session: Session, user: User
):
    item = await service.required(session, m.Activity, institution_id, activity_id)
    teacher = await group_access(session, user.id, institution_id, item.group_id)
    if not teacher and item.status == "draft":
        raise HTTPException(404, "Activity unavailable")
    return service.activity_view(item, teacher)


@router.put("/activities/{activity_id}", response_model=s.ActivityOut)
async def edit_activity(
    institution_id: uuid.UUID,
    activity_id: uuid.UUID,
    data: s.UpdateActivity,
    session: Session,
    user: User,
    publish_now: bool = False,
):
    return service.activity_view(
        await service.update_activity(
            session, user.id, institution_id, activity_id, data, publish_now
        ),
        True,
    )


@router.post("/activities/{activity_id}/publish", response_model=s.ActivityOut)
async def publish(
    institution_id: uuid.UUID, activity_id: uuid.UUID, session: Session, user: User
):
    return service.activity_view(
        await service.publish(session, user.id, institution_id, activity_id), True
    )


@router.get("/activities/{activity_id}/revisions")
async def revisions(
    institution_id: uuid.UUID, activity_id: uuid.UUID, session: Session, user: User
):
    activity = await service.required(session, m.Activity, institution_id, activity_id)
    await group_access(session, user.id, institution_id, activity.group_id, write=True)
    rows = (
        await session.scalars(
            select(m.ActivityRevision)
            .where(m.ActivityRevision.activity_id == activity_id)
            .order_by(m.ActivityRevision.revision)
        )
    ).all()
    return [
        {"revision": row.revision, "content": row.content, "created_at": row.created_at}
        for row in rows
    ]


async def _authorized_preview_activity(
    institution_id: uuid.UUID,
    activity_id: uuid.UUID,
    session: Session,
    user: User,
):
    activity = await service.required(session, m.Activity, institution_id, activity_id)
    if activity.author_id == user.id:
        await require_institution(session, user.id, institution_id, "classroom:teach")
    else:
        await group_access(session, user.id, institution_id, activity.group_id, write=True)
    return activity


async def _preview_snapshots(
    session: AsyncSession,
    activity: m.Activity,
):
    snapshots = activity.content.get("snapshots")
    if snapshots is None:
        entries = activity.content["questions"]
        question_ids = [uuid.UUID(entry["question_id"]) for entry in entries]
        rows = (
            (
                await session.scalars(
                    select(m.Question).where(
                        m.Question.institution_id == activity.institution_id,
                        m.Question.id.in_(question_ids),
                    )
                )
            ).all()
            if question_ids
            else []
        )
        by_id = {question.id: question for question in rows}
        snapshots = []
        for entry, question_id in zip(entries, question_ids, strict=True):
            question = by_id.get(question_id)
            if question is None:
                raise HTTPException(404, "Question not found")
            snapshots.append(
                {
                    "id": str(question.id),
                    "points": entry["points"],
                    "content": question.content,
                }
            )
    return snapshots


async def _preview_question(
    session: AsyncSession, activity: m.Activity, question_id: uuid.UUID
):
    key = str(question_id)
    snapshots = activity.content.get("snapshots")
    if snapshots is not None:
        snapshot = next((item for item in snapshots if str(item["id"]) == key), None)
        if snapshot is not None:
            return snapshot
    else:
        entry = next(
            (
                item
                for item in activity.content["questions"]
                if str(item["question_id"]) == key
            ),
            None,
        )
        if entry is not None:
            question = await service.required(
                session, m.Question, activity.institution_id, question_id
            )
            return {"id": key, "points": entry["points"], "content": question.content}
    raise HTTPException(404, "Question not found")


@router.post(
    "/activities/{activity_id}/preview/questions/{question_id}/check",
    response_model=s.PreviewAnswerOut,
    response_model_exclude_none=True,
)
async def check_preview_answer(
    institution_id: uuid.UUID,
    activity_id: uuid.UUID,
    question_id: uuid.UUID,
    data: s.PreviewAnswerIn,
    session: Session,
    user: User,
):
    from app.classroom.grading import objective_grade

    activity = await _authorized_preview_activity(
        institution_id, activity_id, session, user
    )
    question = await _preview_question(session, activity, question_id)
    result = objective_grade(question["content"], data.answer, question["points"])
    feedback = question["content"].get("feedback", "").strip()
    extra = {"feedback": feedback} if feedback else {}
    if result["manual"]:
        return {"status": "manual", **extra}
    correct = Decimal(result["points"]) == Decimal(question["points"])
    status = "correct" if correct else "incorrect"
    if question["content"]["kind"] == "matching" and isinstance(data.answer, dict):
        expected = question["content"]["pairs"]
        return {
            "status": status,
            **extra,
            "pair_results": {
                category: expected[category] == option
                for category, option in data.answer.items()
                if category in expected
            },
        }
    return {"status": status, **extra}


@router.get("/activities/{activity_id}/preview")
async def preview(
    institution_id: uuid.UUID,
    activity_id: uuid.UUID,
    session: Session,
    user: User,
    exam_document: bool = False,
):
    from app.classroom.grading import public_question, question_section_rank

    activity = await _authorized_preview_activity(
        institution_id, activity_id, session, user
    )
    if exam_document and activity.content.get("kind") != "exam":
        raise HTTPException(422, "Only exams have a printable template")
    snapshots = await _preview_snapshots(session, activity)
    result: dict[str, object] = {
        "questions": sorted(
            (public_question(question) for question in snapshots),
            key=question_section_rank,
        )
    }
    if exam_document:
        metadata = await repo.exam_document_metadata(session, activity)
        if metadata is None:
            raise HTTPException(404, "Classroom metadata is unavailable")
        result["document"] = {
            **metadata,
            "objectives": list(
                dict.fromkeys(
                    objective
                    for snapshot in snapshots
                    for objective in snapshot["content"].get("objectives", [])
                )
            ),
        }
    return result
