import uuid

from fastapi import APIRouter, HTTPException, Request

from app.classroom import models as m
from app.classroom import schemas as s
from app.classroom import service
from app.classroom.policies import group_access
from app.classroom.routes.dependencies import Session, User

router = APIRouter()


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
