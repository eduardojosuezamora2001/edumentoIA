import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.models import (
    Group,
    Offering,
    ProgramSubject,
    Subject,
    TeachingAssignment,
)
from app.classroom import models as m
from app.classroom import repository as repo
from app.classroom import schemas as s
from app.classroom import service
from app.classroom.policies import group_access
from app.core.database import get_session
from app.identity_access.auth import CurrentUser, current_user
from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    Role,
    RolePermission,
)
from app.students.models import Enrollment, StudentInstitutionRecord

router = APIRouter(prefix="/api/v1/institutions/{institution_id}", tags=["classroom"])
Session = Annotated[AsyncSession, Depends(get_session)]
User = Annotated[CurrentUser, Depends(current_user)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.get("/classrooms")
async def classrooms(institution_id: uuid.UUID, session: Session, user: User):
    member_ids = select(InstitutionMembership.id).where(
        InstitutionMembership.institution_id == institution_id,
        InstitutionMembership.user_id == user.id,
        InstitutionMembership.status == "active",
    )
    enrolled_groups = (
        select(Enrollment.group_id)
        .join(
            StudentInstitutionRecord,
            StudentInstitutionRecord.id == Enrollment.record_id,
        )
        .join(
            InstitutionMembership,
            InstitutionMembership.user_id == StudentInstitutionRecord.linked_user_id,
        )
        .join(
            InstitutionMembershipRole,
            InstitutionMembershipRole.membership_id == InstitutionMembership.id,
        )
        .join(Role, Role.id == InstitutionMembershipRole.role_id)
        .where(
            Enrollment.institution_id == institution_id,
            Enrollment.status == "active",
            StudentInstitutionRecord.institution_id == institution_id,
            StudentInstitutionRecord.status == "active",
            StudentInstitutionRecord.linked_user_id == user.id,
            InstitutionMembership.institution_id == institution_id,
            InstitutionMembership.status == "active",
            Role.scope_type == "institution",
            Role.name == "student",
        )
    )
    learner_groups = select(m.Participant.group_id).where(
        m.Participant.membership_id.in_(member_ids),
        m.Participant.status == "active",
        m.Participant.group_id.in_(enrolled_groups),
    )
    teaching_members = (
        select(InstitutionMembershipRole.membership_id)
        .join(
            RolePermission, RolePermission.role_id == InstitutionMembershipRole.role_id
        )
        .where(
            InstitutionMembershipRole.membership_id.in_(member_ids),
            RolePermission.permission == "classroom:teach",
        )
    )
    teacher_groups = select(TeachingAssignment.group_id).where(
        TeachingAssignment.membership_id.in_(teaching_members),
        TeachingAssignment.status == "active",
    )
    academic_manager = (
        select(InstitutionMembershipRole.membership_id)
        .join(Role, Role.id == InstitutionMembershipRole.role_id)
        .join(RolePermission, RolePermission.role_id == Role.id)
        .where(
            InstitutionMembershipRole.membership_id.in_(member_ids),
            Role.scope_type == "institution",
            RolePermission.permission == "academic:manage",
        )
        .exists()
    )
    from app.tenancy.models import Institution

    rows = (
        await session.execute(
            select(Group, Subject.name)
            .join(Institution, Institution.id == Group.institution_id)
            .join(Offering, Offering.id == Group.offering_id)
            .join(ProgramSubject, ProgramSubject.id == Offering.program_subject_id)
            .join(Subject, Subject.id == ProgramSubject.subject_id)
            .where(
                Institution.status == "active",
                Group.institution_id == institution_id,
                Group.id.in_(learner_groups)
                | Group.id.in_(teacher_groups)
                | (academic_manager & (Group.status == "active")),
            )
            .order_by(Group.code)
        )
    ).all()
    return [
        {"id": row.id, "code": row.code, "subject_name": subject}
        for row, subject in rows
    ]


@router.get("/classrooms/{group_id}/access")
async def access(
    institution_id: uuid.UUID, group_id: uuid.UUID, session: Session, user: User
):
    from app.core.config import get_settings

    teacher = await group_access(session, user.id, institution_id, group_id)
    code, subject_name, subject_id = (
        await session.execute(
            select(Group.code, Subject.name, Subject.id)
            .join(Offering, Offering.id == Group.offering_id)
            .join(ProgramSubject, ProgramSubject.id == Offering.program_subject_id)
            .join(Subject, Subject.id == ProgramSubject.subject_id)
            .where(Group.id == group_id, Group.institution_id == institution_id)
        )
    ).one()
    return {
        "teacher": teacher,
        "code": code,
        "subject_name": subject_name,
        "subject_id": subject_id,
        "ai_available": bool(
            get_settings().ai_api_url
            and get_settings().ai_chat_model
            and get_settings().ai_embedding_model
            and (get_settings().ai_embedding_api_url or get_settings().ai_api_url)
        ),
        "storage_available": bool(get_settings().supabase_storage_secret_key),
    }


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


@router.put("/classrooms/{group_id}/participants", response_model=s.EntityOut)
async def participant(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    data: s.ParticipantIn,
    session: Session,
    user: User,
):
    return await service.participant(session, user.id, institution_id, group_id, data)


@router.get("/classrooms/{group_id}/activities", response_model=list[s.ActivityOut])
async def activities(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    session: Session,
    user: User,
    limit: Limit = 30,
    offset: Offset = 0,
):
    teacher = await group_access(session, user.id, institution_id, group_id)
    rows = await repo.activity_list(
        session, institution_id, group_id, teacher, limit, offset
    )
    return [service.activity_view(item, teacher) for item in rows]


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
):
    item = await service.create_activity(
        session, user.id, institution_id, group_id, data, publish_now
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
    if result["manual"]:
        return {"status": "manual"}
    correct = Decimal(result["points"]) == Decimal(question["points"])
    status = "correct" if correct else "incorrect"
    if question["content"]["kind"] == "matching" and isinstance(data.answer, dict):
        expected = question["content"]["pairs"]
        return {
            "status": status,
            "pair_results": {
                category: expected[category] == option
                for category, option in data.answer.items()
                if category in expected
            },
        }
    return {"status": status}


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
    result = {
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


@router.post("/activities/{activity_id}/submissions", status_code=201)
async def submission(
    institution_id: uuid.UUID,
    activity_id: uuid.UUID,
    data: s.SubmissionIn,
    session: Session,
    user: User,
):
    return await service.submit_work(
        session, user.id, institution_id, activity_id, data
    )


@router.get("/activities/{activity_id}/submissions")
async def submissions(
    institution_id: uuid.UUID, activity_id: uuid.UUID, session: Session, user: User
):
    activity = await service.required(session, m.Activity, institution_id, activity_id)
    teacher = await group_access(session, user.id, institution_id, activity.group_id)
    query = (
        select(m.Submission)
        .where(m.Submission.activity_id == activity_id)
        .order_by(m.Submission.submitted_at)
        .limit(100)
    )
    if not teacher:
        query = query.where(m.Submission.owner_id == user.id)
    return [
        {
            "id": row.id,
            "owner_id": row.owner_id,
            "content": {
                key: value
                for key, value in row.content.items()
                if key != "grade" or teacher or value.get("release")
            },
            "submitted_at": row.submitted_at,
        }
        for row in (await session.scalars(query)).all()
    ]


@router.put("/submissions/{submission_id}/grade")
async def grade_submission(
    institution_id: uuid.UUID,
    submission_id: uuid.UUID,
    data: s.SubmissionGradeIn,
    session: Session,
    user: User,
):
    return await service.grade_submission(
        session, user.id, institution_id, submission_id, data
    )


@router.post("/activities/{activity_id}/attachments", status_code=201)
async def upload_attachment(
    institution_id: uuid.UUID,
    activity_id: uuid.UUID,
    request: Request,
    session: Session,
    user: User,
    name: Annotated[str, Query(min_length=1, max_length=200)],
):
    payload = bytearray()
    async for part in request.stream():
        payload.extend(part)
        if len(payload) > 10 * 1024 * 1024:
            raise HTTPException(413, "File exceeds 10 MiB")
    return await service.upload_attachment(
        session, user.id, institution_id, activity_id, name, bytes(payload)
    )


@router.get("/activities/{activity_id}/attachments")
async def attachments(
    institution_id: uuid.UUID, activity_id: uuid.UUID, session: Session, user: User
):
    rows = await service.attachment_list(session, user.id, institution_id, activity_id)
    return [
        {
            "id": row.id,
            "name": row.name,
            "size": row.size,
            "mine": row.uploader_id == user.id,
            "purpose": row.purpose,
        }
        for row in rows
    ]


@router.get("/activities/{activity_id}/attachments/{attachment_id}/url")
async def attachment_url(
    institution_id: uuid.UUID,
    activity_id: uuid.UUID,
    attachment_id: uuid.UUID,
    session: Session,
    user: User,
):
    from app.classroom.storage import signed_url

    rows = await service.attachment_list(
        session, user.id, institution_id, activity_id, attachment_id=attachment_id
    )
    item = rows[0] if rows else None
    if item is None:
        raise HTTPException(404, "Attachment unavailable")
    return {"url": await signed_url(item.object_key), "expires_in": 60}


@router.post("/classrooms/{group_id}/question-media", status_code=201)
async def upload_question_media(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    request: Request,
    session: Session,
    user: User,
):
    from app.classroom import storage

    await group_access(session, user.id, institution_id, group_id, write=True)
    payload = bytearray()
    async for chunk in request.stream():
        if len(payload) + len(chunk) > 10 * 1024 * 1024:
            raise HTTPException(413, "Media exceeds 10 MiB")
        payload.extend(chunk)
    mime = storage.question_media_type(bytes(payload))
    media_id = uuid.uuid4()
    kind = mime.split("/")[0]
    await storage.upload(
        f"{institution_id}/{group_id}/questions/{kind}/{media_id}", bytes(payload), mime
    )
    return {"id": media_id, "kind": kind}


@router.post("/classrooms/{group_id}/questions/{question_id}/media/{media_id}")
async def teacher_question_media(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    question_id: uuid.UUID,
    media_id: uuid.UUID,
    session: Session,
    user: User,
):
    from app.classroom import storage

    keys = await _teacher_question_media_keys(
        institution_id, group_id, question_id, [media_id], session, user
    )
    return {"url": await storage.signed_url(keys[media_id]), "remaining": None}


async def _teacher_question_media_keys(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    question_id: uuid.UUID,
    media_ids: list[uuid.UUID],
    session: Session,
    user: User,
):
    await group_access(session, user.id, institution_id, group_id, write=True)
    question = await service.required(session, m.Question, institution_id, question_id)
    if question.author_id != user.id:
        raise HTTPException(404, "Question unavailable")
    entries = {entry["id"]: entry for entry in question.content.get("media", [])}
    keys: dict[uuid.UUID, str] = {}
    for media_id in media_ids:
        entry = entries.get(str(media_id))
        if not entry:
            raise HTTPException(404, "Question media unavailable")
        source_group = entry.get("group_id") or question.content["media_group_id"]
        keys[media_id] = (
            f"{institution_id}/{source_group}/questions/{entry['kind']}/{media_id}"
        )
    return keys


@router.post(
    "/classrooms/{group_id}/questions/{question_id}/media",
    response_model=s.PreviewMediaOut,
)
async def teacher_question_media_batch(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    question_id: uuid.UUID,
    data: s.PreviewMediaIn,
    session: Session,
    user: User,
):
    from app.classroom import storage

    keys = await _teacher_question_media_keys(
        institution_id, group_id, question_id, data.media_ids, session, user
    )
    urls = await storage.signed_urls(list(keys.values()))
    return {
        "urls": {
            str(media_id): urls[key] for media_id, key in keys.items() if key in urls
        }
    }


@router.post(
    "/attempts/{attempt_id}/questions/{question_id}/media",
    response_model=s.PreviewMediaOut,
)
async def attempt_visual_media(
    institution_id: uuid.UUID,
    attempt_id: uuid.UUID,
    question_id: uuid.UUID,
    data: s.PreviewMediaIn,
    session: Session,
    user: User,
):
    return await service.authorize_attempt_visual_media(
        session, user.id, institution_id, attempt_id, question_id, data.media_ids
    )


@router.post("/attempts/{attempt_id}/questions/{question_id}/media/{media_id}")
async def attempt_media(
    institution_id: uuid.UUID,
    attempt_id: uuid.UUID,
    question_id: uuid.UUID,
    media_id: uuid.UUID,
    session: Session,
    user: User,
    request_id: uuid.UUID | None = None,
):
    return await service.authorize_attempt_media(
        session,
        user.id,
        institution_id,
        attempt_id,
        question_id,
        media_id,
        request_id=request_id,
    )


@router.get("/attempts/{attempt_id}/questions/{question_id}/media/{media_id}/status")
async def attempt_media_status(
    institution_id: uuid.UUID,
    attempt_id: uuid.UUID,
    question_id: uuid.UUID,
    media_id: uuid.UUID,
    session: Session,
    user: User,
):
    return await service.authorize_attempt_media(
        session,
        user.id,
        institution_id,
        attempt_id,
        question_id,
        media_id,
        status_only=True,
    )
