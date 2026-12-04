from urllib.parse import quote

from fastapi import HTTPException

from app.classroom.storage import storage_request
from app.core.config import get_settings


async def private_bucket() -> str:
    bucket = quote(get_settings().curriculum_storage_bucket, safe="")
    response = await storage_request("GET", f"bucket/{bucket}")
    if response.json().get("public") is not False:
        raise HTTPException(503, "Curriculum bucket must be private")
    return bucket


async def upload(key: str, payload: bytes):
    bucket = await private_bucket()
    await storage_request(
        "POST",
        f"object/{bucket}/{key}",
        content=payload,
        headers={"Content-Type": "application/pdf", "x-upsert": "false"},
    )


async def download(key: str) -> bytes:
    bucket = await private_bucket()
    return (await storage_request("GET", f"object/{bucket}/{key}")).content


async def remove(key: str) -> None:
    bucket = await private_bucket()
    await storage_request("DELETE", f"object/{bucket}", json={"prefixes": [key]})


async def signed_url(key: str) -> str:
    bucket = await private_bucket()
    response = await storage_request(
        "POST", f"object/sign/{bucket}/{key}", json={"expiresIn": 60}
    )
    path = response.json()["signedURL"]
    base = get_settings().supabase_url
    if not base or not path.startswith("/object/sign/"):
        raise HTTPException(502, "Invalid signed URL")
    return f"{base.rstrip('/')}/storage/v1{path}"
