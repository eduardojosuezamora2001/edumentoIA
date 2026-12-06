from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.classroom import schemas, service, storage
from app.classroom.routes import media as media_routes


@pytest.mark.anyio
async def test_attempt_batch_only_signs_visual_media_from_active_attempt(monkeypatch):
    institution, attempt_id, question, actor, group, image, video, audio, unknown = [
        uuid4() for _ in range(9)
    ]
    attempt = SimpleNamespace(status="in_progress")
    activity = SimpleNamespace(
        content={
            "snapshots": [
                {
                    "id": str(question),
                    "content": {
                        "media_group_id": str(group),
                        "media": [
                            {"id": str(image), "kind": "image"},
                            {"id": str(video), "kind": "video"},
                            {"id": str(audio), "kind": "audio"},
                        ],
                    },
                }
            ]
        }
    )
    access = AsyncMock(return_value=(attempt, activity, False))
    monkeypatch.setattr(service, "access_attempt", access)
    sign = AsyncMock(
        side_effect=lambda keys: dict.fromkeys(keys, "https://example.test/private")
    )
    monkeypatch.setattr(storage, "signed_urls", sign)
    session = MagicMock(spec=AsyncSession)

    async def request(ids):
        return await media_routes.attempt_visual_media(
            institution,
            attempt_id,
            question,
            schemas.PreviewMediaIn(media_ids=ids),
            session,
            SimpleNamespace(id=actor),
        )

    result = await request([image, video, image])
    access.assert_awaited_once_with(session, actor, institution, attempt_id)
    sign.assert_awaited_once_with(
        [
            f"{institution}/{group}/questions/image/{image}",
            f"{institution}/{group}/questions/video/{video}",
        ]
    )
    assert set(result["urls"]) == {str(image), str(video)}

    for rejected in (audio, unknown):
        with pytest.raises(HTTPException) as denied:
            await request([image, rejected])
        assert denied.value.status_code == 404
    attempt.status = "submitted"
    with pytest.raises(HTTPException) as closed:
        await request([image])
    assert closed.value.status_code == 409
    assert sign.await_count == 1


@pytest.mark.anyio
async def test_teacher_media_batch_reuses_one_privacy_check_and_one_signature_call(
    monkeypatch,
):
    institution, group, question, teacher, image, video = [uuid4() for _ in range(6)]
    resource = SimpleNamespace(
        author_id=teacher,
        content={
            "media_group_id": str(group),
            "media": [
                {"id": str(image), "kind": "image"},
                {"id": str(video), "kind": "video"},
            ],
        },
    )
    permission = AsyncMock()
    monkeypatch.setattr(media_routes, "group_access", permission)
    monkeypatch.setattr(service, "required", AsyncMock(return_value=resource))
    monkeypatch.setattr(
        storage,
        "get_settings",
        lambda: SimpleNamespace(
            classroom_storage_bucket="private",
            supabase_url="https://storage.example.test",
        ),
    )
    keys = [
        f"{institution}/{group}/questions/image/{image}",
        f"{institution}/{group}/questions/video/{video}",
    ]
    request = AsyncMock(
        side_effect=[
            httpx.Response(200, json={"public": False}),
            httpx.Response(
                200,
                json=[
                    {
                        "path": key,
                        "error": None,
                        "signedURL": f"/object/sign/private/{key}?token=test",
                    }
                    for key in keys
                ],
            ),
        ]
    )
    monkeypatch.setattr(storage, "storage_request", request)
    session = MagicMock(spec=AsyncSession)
    user = SimpleNamespace(id=teacher)

    result = await media_routes.teacher_question_media_batch(
        institution,
        group,
        question,
        schemas.PreviewMediaIn(media_ids=[image, video]),
        session,
        user,
    )
    assert set(result["urls"]) == {str(image), str(video)}
    assert request.await_count == 2
    request.assert_awaited_with(
        "POST", "object/sign/private", json={"expiresIn": 60, "paths": keys}
    )
    permission.assert_awaited_once_with(
        session, teacher, institution, group, write=True
    )

    with pytest.raises(HTTPException) as denied:
        await media_routes.teacher_question_media_batch(
            institution,
            group,
            question,
            schemas.PreviewMediaIn(media_ids=[image, uuid4()]),
            session,
            user,
        )
    assert denied.value.status_code == 404
    assert request.await_count == 2


@pytest.mark.anyio
async def test_audio_authorizations_stop_at_configured_limit(monkeypatch):
    institution, attempt_id, question, media, group, user = [uuid4() for _ in range(6)]
    session = MagicMock(spec=AsyncSession)
    session.scalar = AsyncMock(side_effect=[0, 1, 2, 3])
    attempt = SimpleNamespace(id=attempt_id, status="in_progress")
    activity = SimpleNamespace(
        content={
            "snapshots": [
                {
                    "id": str(question),
                    "content": {
                        "media_group_id": str(group),
                        "media": [{"id": str(media), "kind": "audio", "play_limit": 3}],
                    },
                }
            ]
        }
    )
    monkeypatch.setattr(
        service, "access_attempt", AsyncMock(return_value=(attempt, activity, False))
    )
    sign = AsyncMock(return_value="https://example.test/private")
    monkeypatch.setattr(storage, "signed_url", sign)
    for remaining in (2, 1, 0):
        result = await media_routes.attempt_media(
            institution, attempt_id, question, media, session, SimpleNamespace(id=user)
        )
        assert result["remaining"] == remaining
    with pytest.raises(HTTPException) as denied:
        await media_routes.attempt_media(
            institution, attempt_id, question, media, session, SimpleNamespace(id=user)
        )
    assert denied.value.status_code == 409
    assert sign.await_count == 3
