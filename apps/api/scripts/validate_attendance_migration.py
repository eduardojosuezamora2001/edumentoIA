"""Apply attendance DDL inside a temporary PostgreSQL schema and roll it back."""

import asyncio
import importlib.util
import sys
import uuid
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app import main as app_main  # noqa: F401
from app.core.config import get_settings
from app.core.database import Base


async def main() -> None:
    settings = get_settings()
    if not settings.database_url or settings.app_env not in ("local", "test"):
        raise RuntimeError("Local or test DATABASE_URL required")
    name = "attendance_validation_" + uuid.uuid4().hex
    engine = create_async_engine(settings.database_url)
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            try:
                await connection.execute(text(f'CREATE SCHEMA "{name}"'))
                scoped = await connection.execution_options(
                    schema_translate_map={None: name}
                )
                preexisting = [
                    table
                    for table in Base.metadata.sorted_tables
                    if table.name
                    not in {
                        "class_sessions",
                        "attendance_entries",
                        "attendance_revisions",
                        "attendance_justifications",
                        "curriculum_documents",
                        "curriculum_document_versions",
                        "document_processing_jobs",
                        "document_chunks",
                        "curriculum_adoptions",
                        "rag_conversations",
                        "rag_messages",
                        "lesson_plans",
                        "lesson_plan_revisions",
                        "rag_daily_usage",
                        "institution_circuit_assignments",
                        "mep_territorial_proposals",
                    }
                ]
                await scoped.run_sync(
                    lambda sync: Base.metadata.create_all(sync, tables=preexisting)
                )
                await connection.execute(
                    text(f'SET LOCAL search_path TO "{name}", public')
                )

                def apply(sync) -> None:
                    path = (
                        Path(__file__).resolve().parents[1]
                        / "alembic/versions/f480c4a1b2d3_attendance.py"
                    )
                    spec = importlib.util.spec_from_file_location(
                        "attendance_migration", path
                    )
                    assert spec and spec.loader
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    with Operations.context(MigrationContext.configure(sync)):
                        module.upgrade()

                await connection.run_sync(apply)
                protected = (
                    await connection.execute(
                        text(
                            "SELECT count(*) FROM pg_class c JOIN pg_namespace n "
                            "ON n.oid=c.relnamespace WHERE n.nspname=:name "
                            "AND c.relkind='r' AND c.relrowsecurity"
                        ),
                        {"name": name},
                    )
                ).scalar_one()
                assert protected == 4, "Every attendance table must use RLS"
                print("4 protected attendance tables; transaction will be rolled back")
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
        print(f"Validation failed: {type(exc).__name__}")
        raise SystemExit(1) from None
