import uuid
from dataclasses import dataclass
from typing import Annotated

import httpx
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import create_session_factory
from app.identity_access.browser import (
    browser_origin,
    router,
    session_access_token,
    session_digest,
)

bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    id: uuid.UUID
    email: str | None
    email_verified: bool = False


async def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    request: Request,
) -> CurrentUser:
    settings = get_settings()
    digest = session_digest(request)
    expected_user = request.headers.get("x-edumentor-user")
    if digest and not credentials:
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            browser_origin(request)
            if not expected_user:
                raise HTTPException(403, "Missing browser identity")
        token = await session_access_token(digest)
    else:
        token = credentials.credentials if credentials else None
    if not token or not settings.supabase_url or not settings.supabase_publishable_key:
        raise HTTPException(401, "Authentication unavailable")

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(
                f"{settings.supabase_url.rstrip('/')}/auth/v1/user",
                headers={
                    "apikey": settings.supabase_publishable_key,
                    "Authorization": f"Bearer {token}",
                },
            )
        if response.status_code == 429 or response.status_code >= 500:
            raise HTTPException(503, "Authentication unavailable")
        if response.status_code != 200:
            raise HTTPException(401, "Invalid access token")
        payload = response.json()
        user_id = uuid.UUID(payload["id"])
        if (payload.get("app_metadata") or {}).get("enrollment_activation"):
            async with create_session_factory()() as session:
                activated = await session.scalar(
                    text(
                        "SELECT 1 FROM enrollment_activations WHERE id = :id AND user_id = :user_id"
                    ),
                    {
                        "id": uuid.UUID(
                            payload["app_metadata"]["enrollment_activation"]
                        ),
                        "user_id": user_id,
                    },
                )
            if not activated:
                raise HTTPException(401, "Account activation required")
        if marker := (payload.get("app_metadata") or {}).get("mep_teacher_activation"):
            try:
                activation_id = uuid.UUID(hex=marker)
            except (ValueError, TypeError) as exc:
                raise HTTPException(401, "Account activation required") from exc
            async with create_session_factory()() as session:
                activated = await session.scalar(
                    text(
                        "SELECT 1 FROM mep_teacher_onboardings "
                        "WHERE id = :id AND user_id = :user_id AND status = 'activated'"
                    ),
                    {"id": activation_id, "user_id": user_id},
                )
            if not activated:
                raise HTTPException(401, "Account activation required")
        if (
            digest
            and not credentials
            and expected_user
            and payload["id"] != expected_user
        ):
            raise HTTPException(409, "Browser identity changed")
        return CurrentUser(
            id=user_id,
            email=payload.get("email"),
            email_verified=bool(payload.get("email_confirmed_at")),
        )
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Authentication unavailable") from exc
    except (KeyError, ValueError) as exc:
        raise HTTPException(401, "Invalid access token") from exc


@router.get("/session")
async def browser_session(user: Annotated[CurrentUser, Depends(current_user)]):
    return {"user": {"id": user.id, "email": user.email}}
