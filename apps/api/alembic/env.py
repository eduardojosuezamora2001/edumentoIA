import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context
from app.academic import models as academic_models  # noqa: F401
from app.attendance import models as attendance_models  # noqa: F401
from app.classroom import models as classroom_models  # noqa: F401
from app.core.config import get_settings
from app.core.database import Base
from app.documents_rag import models as document_models  # noqa: F401
from app.gradebook import models as gradebook_models  # noqa: F401
from app.identity_access import models as identity_models  # noqa: F401
from app.insights import models as insights_models  # noqa: F401
from app.students import models as student_models  # noqa: F401
from app.tenancy import models as tenancy_models  # noqa: F401
from app.tenancy import territorial_models  # noqa: F401

config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_database_url() -> str:
    url = get_settings().database_url
    if not url:
        raise RuntimeError("DATABASE_URL is required for migrations")
    return url


def run_migrations_offline() -> None:
    context.configure(
        url=get_database_url(), target_metadata=target_metadata, literal_binds=True
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = get_database_url()
    engine = async_engine_from_config(
        configuration, prefix="sqlalchemy.", poolclass=pool.NullPool
    )
    async with engine.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_async_migrations())
