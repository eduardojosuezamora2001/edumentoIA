from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.classroom import router, service, storage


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
        result = await router.attempt_media(
            institution, attempt_id, question, media, session, SimpleNamespace(id=user)
        )
        assert result["remaining"] == remaining
    with pytest.raises(HTTPException) as denied:
        await router.attempt_media(
            institution, attempt_id, question, media, session, SimpleNamespace(id=user)
        )
    assert denied.value.status_code == 409
    assert sign.await_count == 3
