import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import select

from app.classroom import models as m
from app.classroom import schemas as s
from app.classroom import service
from app.classroom.policies import group_access
from app.classroom.routes.dependencies import Session, User

router = APIRouter()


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
