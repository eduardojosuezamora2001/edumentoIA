from contextlib import contextmanager
from contextvars import ContextVar
from urllib.parse import quote

import httpx
from fastapi import HTTPException

from app.core.config import get_settings

_storage_client: ContextVar[httpx.AsyncClient | None] = ContextVar(
    "classroom_storage_client", default=None
)


@contextmanager
def bind_storage_client(client: httpx.AsyncClient | None):
    token = _storage_client.set(client)
    try:
        yield
    finally:
        _storage_client.reset(token)


def detect_type(payload: bytes) -> str:
    if not payload or len(payload) > 10 * 1024 * 1024:
        raise HTTPException(413, "File must be between 1 byte and 10 MiB")
    if payload.startswith(b"%PDF-") and b"%%EOF" in payload[-2048:]:
        return "application/pdf"
    if payload.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if payload.startswith(b"\xff\xd8\xff") and payload.endswith(b"\xff\xd9"):
        return "image/jpeg"
    raise HTTPException(415, "Only PDF, PNG and JPEG signatures are accepted")


async def storage_request(method: str, route: str, **kwargs):
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_storage_secret_key:
        raise HTTPException(503, "Private Supabase Storage is not configured")
    key = settings.supabase_storage_secret_key.get_secret_value()
    url = f"{settings.supabase_url.rstrip('/')}/storage/v1/{route}"
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        **kwargs.pop("headers", {}),
    }
    try:
        client = _storage_client.get()
        if client is None:
            async with httpx.AsyncClient(timeout=15) as temporary:
                response = await temporary.request(
                    method, url, headers=headers, **kwargs
                )
        else:
            response = await client.request(method, url, headers=headers, **kwargs)
        response.raise_for_status()
        return response
    except httpx.HTTPError as exc:
        raise HTTPException(502, "Private storage request failed") from exc


async def verify_bucket():
    bucket = quote(get_settings().classroom_storage_bucket, safe="")
    response = await storage_request("GET", f"bucket/{bucket}")
    if response.json().get("public") is not False:
        raise HTTPException(503, "Classroom storage bucket must be private")


async def upload(key: str, payload: bytes, mime: str):
    await verify_bucket()
    bucket = quote(get_settings().classroom_storage_bucket, safe="")
    await storage_request(
        "POST",
        f"object/{bucket}/{key}",
        content=payload,
        headers={"Content-Type": mime, "x-upsert": "false"},
    )


async def signed_url(key: str, *, expires_in: int = 60) -> str:
    settings = get_settings()
    if not settings.supabase_url:
        raise HTTPException(503, "Supabase Storage is not configured")
    await verify_bucket()
    bucket = quote(get_settings().classroom_storage_bucket, safe="")
    response = await storage_request(
        "POST", f"object/sign/{bucket}/{key}", json={"expiresIn": expires_in}
    )
    path = response.json()["signedURL"]
    if not path.startswith("/object/sign/"):
        raise HTTPException(502, "Invalid signed storage URL")
    return f"{settings.supabase_url.rstrip('/')}/storage/v1{path}"


async def signed_urls(keys: list[str], *, expires_in: int = 60) -> dict[str, str]:
    if not keys:
        return {}
    if len(keys) == 1:
        return {keys[0]: await signed_url(keys[0], expires_in=expires_in)}
    await verify_bucket()
    settings = get_settings()
    if not settings.supabase_url:
        raise HTTPException(503, "Supabase Storage is not configured")
    bucket = quote(settings.classroom_storage_bucket, safe="")
    response = await storage_request(
        "POST", f"object/sign/{bucket}", json={"expiresIn": expires_in, "paths": keys}
    )
    rows = response.json()
    if not isinstance(rows, list):
        raise HTTPException(502, "Invalid signed storage response")
    origin = settings.supabase_url.rstrip("/")
    requested = set(keys)
    result: dict[str, str] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        key = row.get("path")
        path = row.get("signedURL")
        if (
            isinstance(key, str)
            and key in requested
            and not row.get("error")
            and isinstance(path, str)
            and path.startswith(f"/object/sign/{bucket}/{key}?")
        ):
            result[key] = f"{origin}/storage/v1{path}"
    return result


def question_media_type(payload: bytes) -> str:
    if payload.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if payload.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if payload.startswith(b"RIFF") and payload[8:12] == b"WAVE":
        return "audio/wav"
    if payload.startswith(b"ID3") or (
        len(payload) > 2 and payload[0] == 255 and payload[1] & 0xE0 == 0xE0
    ):
        return "audio/mpeg"
    if payload[4:8] == b"ftyp":
        return "video/mp4"
    raise HTTPException(415, "Unsupported question media")
