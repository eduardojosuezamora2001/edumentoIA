"""Verify a platform verifier's Supabase password login and FastAPI access."""

import asyncio
import getpass

import httpx

from app.core.config import get_settings
from app.main import app


async def verify(email: str, password: str) -> None:
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise RuntimeError("Supabase Auth configuration is required")
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(
            f"{settings.supabase_url.rstrip('/')}/auth/v1/token?grant_type=password",
            headers={"apikey": settings.supabase_publishable_key},
            json={"email": email, "password": password},
        )
        response.raise_for_status()
        token = response.json()["access_token"]
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://local-api"
    ) as client:
        response = await client.get(
            "/api/v1/me/platform-capabilities",
            headers={"Authorization": f"Bearer {token}"},
        )
        response.raise_for_status()
        if response.json() != {"can_verify_organizations": True}:
            raise RuntimeError("The account lacks platform verifier access")


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    args = parser.parse_args()
    password = getpass.getpass("Supabase Auth password: ")
    asyncio.run(verify(args.email, password))
    print("Password login and platform capability verified")


if __name__ == "__main__":
    main()
