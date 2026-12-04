"""Check the new schema in an uncommitted, isolated PostgreSQL schema."""

import asyncio
import importlib.util
import sys
import uuid
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings


async def main() -> None:
    settings = get_settings()
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL required")
    name = "f4_validation_" + uuid.uuid4().hex
    engine = create_async_engine(settings.database_url)
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            try:
                await connection.execute(text(f'CREATE SCHEMA "{name}"'))
                await connection.execute(
                    text(f'SET LOCAL search_path TO "{name}", public')
                )

                def apply(sync) -> None:
                    path = (
                        Path(__file__).resolve().parents[1]
                        / "alembic/versions/eee9b5e4d5b9_student_enrollment_foundation.py"
                    )
                    spec = importlib.util.spec_from_file_location(
                        "student_migration", path
                    )
                    assert spec and spec.loader
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    with Operations.context(MigrationContext.configure(sync)):
                        module.upgrade()

                await connection.run_sync(apply)
                rows = (
                    await connection.execute(
                        text(
                            "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                            "WHERE n.nspname=:name AND c.relkind='r' AND c.relrowsecurity"
                        ),
                        {"name": name},
                    )
                ).scalar_one()
                assert rows == 3, "All student tables must have RLS"
                print("3 protected student tables; transaction will be rolled back")
            finally:
                await transaction.rollback()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    try:
        asyncio.run(main())
    except Exception as exc:  # noqa: BLE001
        # Database driver messages can include private connection settings.
        print(f"Validation failed: {type(exc).__name__}")
        raise SystemExit(1) from None
