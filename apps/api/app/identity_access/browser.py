"""Browser auth over a revocable server-side session."""

from base64 import urlsafe_b64encode
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import create_session_factory

router = APIRouter(prefix="/api/v1/auth")
LIFETIME = timedelta(hours=8)
IDLE = timedelta(minutes=30)


def cookie_name(kind: str = "session") -> str:
    prefix = "" if get_settings().app_env == "local" else "__Host-"
    return f"{prefix}edumentor-{kind}"


def cookie_options() -> dict[str, Any]:
    return {
        "httponly": True,
        "secure": get_settings().app_env != "local",
        "samesite": "strict",
        "path": "/",
    }


def browser_origin(request: Request) -> str:
    origins = request.headers.getlist("origin")
    if len(origins) != 1 or origins[0] not in get_settings().cors_origins:
        raise HTTPException(403, "Origin not allowed")
    if request.headers.getlist("x-edumentor-request") != ["1"]:
        raise HTTPException(403, "Missing browser request header")
    return origins[0]


def session_digest(request: Request) -> str | None:
    value = request.cookies.get(cookie_name())
    if value and len(value) == 43:
        return sha256(value.encode()).hexdigest()
    return None


async def auth_request(
    path: str, payload: dict[str, Any], token: str | None = None
) -> dict[str, Any]:
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise HTTPException(503, "Authentication unavailable")
    headers = {"apikey": settings.supabase_publishable_key}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            result = await client.post(
                f"{settings.supabase_url.rstrip('/')}/auth/v1/{path}",
                headers=headers,
                json=payload,
            )
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Authentication unavailable") from exc
    if result.status_code == 429:
        raise HTTPException(429, "Try again later")
    if result.status_code in (400, 401, 403, 422):
        raise HTTPException(401, "Authentication rejected")
    if not result.is_success:
        raise HTTPException(503, "Authentication unavailable")
    return result.json() if result.content else {}


def token_values(payload: dict[str, Any], now: datetime) -> dict[str, Any]:
    try:
        return {
            "access": str(payload["access_token"]),
            "refresh": str(payload["refresh_token"]),
            "refresh_at": now
            + timedelta(seconds=max(0, int(payload["expires_in"]) - 60)),
        }
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(503, "Invalid authentication response") from exc


async def open_session(
    request: Request, response: Response, payload: dict[str, Any]
) -> None:
    now = datetime.now(UTC)
    cookie = token_urlsafe(32)
    digest = sha256(cookie.encode()).hexdigest()
    async with create_session_factory().begin() as db:
        await db.execute(
            text(
                "DELETE FROM public.browser_sessions WHERE expires_at <= :now OR digest = :previous"
            ),
            {"now": now, "previous": session_digest(request)},
        )
        await db.execute(
            text("""
                INSERT INTO public.browser_sessions
                    (digest, access_token, refresh_token, refresh_at, expires_at, idle_until)
                VALUES (:digest, :access, :refresh, :refresh_at, :expires, :idle)
            """),
            {
                **token_values(payload, now),
                "digest": digest,
                "expires": now + LIFETIME,
                "idle": now + IDLE,
            },
        )
    response.set_cookie(
        cookie_name(), cookie, max_age=int(LIFETIME.total_seconds()), **cookie_options()
    )


async def session_access_token(digest: str) -> str:
    async with create_session_factory().begin() as db:
        row = (
            (
                await db.execute(
                    text(
                        "SELECT * FROM public.browser_sessions WHERE digest = :digest FOR UPDATE"
                    ),
                    {"digest": digest},
                )
            )
            .mappings()
            .one_or_none()
        )
        now = datetime.now(UTC)
        if row is None or min(row["expires_at"], row["idle_until"]) <= now:
            raise HTTPException(401, "Session expired")
        values = {
            "access": row["access_token"],
            "refresh": row["refresh_token"],
            "refresh_at": row["refresh_at"],
        }
        if row["refresh_at"] <= now:
            payload = await auth_request(
                "token?grant_type=refresh_token",
                {"refresh_token": row["refresh_token"]},
            )
            values = token_values(payload, now)
        await db.execute(
            text("""
                UPDATE public.browser_sessions SET access_token = :access, refresh_token = :refresh,
                    refresh_at = :refresh_at, idle_until = :idle WHERE digest = :digest
            """),
            {**values, "digest": digest, "idle": now + IDLE},
        )
        return str(values["access"])


class EmailInput(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class PasswordInput(EmailInput):
    password: str = Field(min_length=1, max_length=1024)


class CodeInput(BaseModel):
    code: str = Field(min_length=1, max_length=1024)


@router.post("/password", status_code=204)
async def password_login(
    body: PasswordInput, request: Request, response: Response
) -> None:
    browser_origin(request)
    payload = await auth_request("token?grant_type=password", body.model_dump())
    await open_session(request, response, payload)


@router.post("/email", status_code=204)
async def email_login(body: EmailInput, request: Request, response: Response) -> None:
    from urllib.parse import urlencode

    origin = browser_origin(request)
    verifier = token_urlsafe(48)
    challenge = (
        urlsafe_b64encode(sha256(verifier.encode()).digest()).decode().rstrip("=")
    )
    await auth_request(
        f"otp?{urlencode({'redirect_to': origin})}",
        {
            **body.model_dump(),
            "create_user": False,
            "code_challenge": challenge,
            "code_challenge_method": "s256",
        },
    )
    response.set_cookie(
        cookie_name("pkce"),
        verifier,
        max_age=900,
        **{**cookie_options(), "samesite": "lax"},
    )


@router.post("/callback", status_code=204)
async def email_callback(body: CodeInput, request: Request, response: Response) -> None:
    browser_origin(request)
    verifier = request.cookies.get(cookie_name("pkce"))
    if not verifier:
        raise HTTPException(401, "Start login in this browser")
    payload = await auth_request(
        "token?grant_type=pkce", {"auth_code": body.code, "code_verifier": verifier}
    )
    await open_session(request, response, payload)
    response.delete_cookie(
        cookie_name("pkce"), **{**cookie_options(), "samesite": "lax"}
    )


@router.post("/logout", status_code=204)
async def logout(request: Request, response: Response) -> None:
    browser_origin(request)
    digest = session_digest(request)
    if digest:
        async with create_session_factory().begin() as db:
            await db.execute(
                text("DELETE FROM public.browser_sessions WHERE digest = :digest"),
                {"digest": digest},
            )
    response.delete_cookie(cookie_name(), **cookie_options())
    response.delete_cookie(
        cookie_name("pkce"), **{**cookie_options(), "samesite": "lax"}
    )


async def session_is_active(digest: str) -> bool:
    async with create_session_factory()() as db:
        result = await db.execute(
            text("""
                SELECT 1 FROM public.browser_sessions
                WHERE digest = :digest AND expires_at > now() AND idle_until > now()
            """),
            {"digest": digest},
        )
        return result.scalar_one_or_none() is not None
