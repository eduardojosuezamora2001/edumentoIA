"""Create confirmed synthetic Auth users for manual UI testing.

Run from apps/api. The password is read interactively and never persisted.
"""

import argparse
import asyncio
import getpass
import uuid
from urllib.parse import urlparse

import httpx
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import create_session_factory
from app.identity_access.models import Profile

DEMO_EMAILS = (
    "authority-a@edumentor.example.test",
    "authority-b@edumentor.example.test",
    "director@edumentor.example.test",
    "teacher@edumentor.example.test",
    "administrator@edumentor.example.test",
)


async def create_users(
    project_ref: str, password: str, emails: tuple[str, ...] = DEMO_EMAILS
) -> list[tuple[str, uuid.UUID]]:
    settings = get_settings()
    if settings.app_env != "local":
        raise RuntimeError("Demo Auth bootstrap requires APP_ENV=local")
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
        existing = {
            email: await session.scalar(
                text("SELECT id FROM auth.users WHERE lower(email) = :email"),
                {"email": email},
            )
            for email in emails
        }
    if any(existing.values()):
        raise RuntimeError(
            "One or more demo Auth users already exist; refusing to reset passwords"
        )

    headers = {
        "apikey": secret.get_secret_value(),
        "Authorization": f"Bearer {secret.get_secret_value()}",
    }
    created: list[tuple[str, uuid.UUID]] = []
    async with httpx.AsyncClient(timeout=15.0, headers=headers) as client:
        endpoint = f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users"
        for email in emails:
            response = await client.post(
                endpoint,
                json={"email": email, "password": password, "email_confirm": True},
            )
            response.raise_for_status()
            created.append((email, uuid.UUID(response.json()["id"])))

    async with factory() as session, session.begin():
        for email, user_id in created:
            session.add(Profile(id=user_id, email=email))
    return created


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-ref", required=True)
    parser.add_argument(
        "--email",
        action="append",
        default=[],
        help="Additional synthetic account; repeatable",
    )
    args = parser.parse_args()
    emails = tuple(args.email) if args.email else DEMO_EMAILS
    if any(not email.endswith("@edumentor.example.test") for email in emails) or len(
        set(emails)
    ) != len(emails):
        raise SystemExit(
            "Only unique synthetic edumentor.example.test emails are allowed"
        )
    password = getpass.getpass("Temporary demo password: ")
    for email, user_id in asyncio.run(create_users(args.project_ref, password, emails)):
        print(f"{email}: {user_id}")


if __name__ == "__main__":
    main()
