"""Grant the existing platform verifier role to one explicitly chosen Auth user.

Run only from apps/api. Passwords are read from the terminal and never persisted.
"""

import argparse
import asyncio
import getpass
import uuid
from urllib.parse import urlparse

import httpx
from sqlalchemy import select, text

from app.core.config import get_settings
from app.core.database import create_session_factory
from app.identity_access.models import (
    PlatformMembership,
    PlatformMembershipRole,
    Profile,
    now_utc,
)
from app.tenancy.repository import audit, role_by_name


async def bootstrap(email: str, project_ref: str, password: str) -> uuid.UUID:
    settings = get_settings()
    if settings.app_env != "local":
        raise RuntimeError("Bootstrap is restricted to APP_ENV=local")
    if not settings.database_url or not settings.supabase_url:
        raise RuntimeError("DATABASE_URL and SUPABASE_URL are required")
    if urlparse(settings.supabase_url).hostname != f"{project_ref}.supabase.co":
        raise RuntimeError("SUPABASE_URL does not match --project-ref")
    secret = settings.supabase_storage_secret_key
    if secret is None or not secret.get_secret_value():
        raise RuntimeError("Server-side Supabase secret key is required")
    if len(password) < 8:
        raise ValueError("Password must contain at least eight characters")

    factory = create_session_factory()
    async with factory() as session:
        user_id = await session.scalar(
            text("SELECT id FROM auth.users WHERE lower(email) = lower(:email)"),
            {"email": email},
        )

    headers = {
        "apikey": secret.get_secret_value(),
        "Authorization": f"Bearer {secret.get_secret_value()}",
    }
    async with httpx.AsyncClient(timeout=15.0, headers=headers) as client:
        endpoint = f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users"
        if user_id is None:
            response = await client.post(
                endpoint,
                json={"email": email, "password": password, "email_confirm": True},
            )
            response.raise_for_status()
            user_id = uuid.UUID(response.json()["id"])
        else:
            response = await client.get(f"{endpoint}/{user_id}")
            response.raise_for_status()
            auth_user = response.json()
            if auth_user.get("email", "").casefold() != email.casefold():
                raise RuntimeError("Auth user email does not match the database")
            response = await client.put(
                f"{endpoint}/{user_id}", json={"password": password}
            )
            response.raise_for_status()

    user_id = uuid.UUID(str(user_id))
    async with factory() as session, session.begin():
        profile = await session.get(Profile, user_id)
        if profile is None:
            session.add(Profile(id=user_id, email=email))
        role = await role_by_name(session, "platform", "verifier")
        membership = await session.scalar(
            select(PlatformMembership)
            .where(PlatformMembership.user_id == user_id)
            .with_for_update()
        )
        if membership is None:
            membership = PlatformMembership(user_id=user_id)
            session.add(membership)
            await session.flush()
        membership.status = "active"
        membership.verified_at = now_utc()
        if await session.get(PlatformMembershipRole, (membership.id, role.id)) is None:
            session.add(
                PlatformMembershipRole(membership_id=membership.id, role_id=role.id)
            )
        audit(
            session,
            user_id,
            "platform.bootstrap_verifier",
            target_id=membership.id,
            reason="Explicit local testing bootstrap",
        )
    return user_id


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument("--project-ref", required=True)
    args = parser.parse_args()
    password = getpass.getpass("Temporary Supabase Auth password: ")
    user_id = asyncio.run(bootstrap(args.email, args.project_ref, password))
    print(f"Platform verifier ready for Auth user {user_id}")


if __name__ == "__main__":
    main()
