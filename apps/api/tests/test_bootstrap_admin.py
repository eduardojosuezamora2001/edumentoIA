import asyncio
from types import SimpleNamespace

import pytest

from scripts import bootstrap_platform_admin


def test_bootstrap_refuses_wrong_environment_and_project(monkeypatch):
    settings = SimpleNamespace(
        app_env="production",
        database_url="postgresql+psycopg://unused",
        supabase_url="https://example.supabase.co",
        supabase_storage_secret_key=None,
    )
    monkeypatch.setattr(bootstrap_platform_admin, "get_settings", lambda: settings)
    with pytest.raises(RuntimeError, match="APP_ENV=local"):
        asyncio.run(
            bootstrap_platform_admin.bootstrap(
                "admin@example.test", "expected", "long-password"
            )
        )

    settings.app_env = "local"
    with pytest.raises(RuntimeError, match="project-ref"):
        asyncio.run(
            bootstrap_platform_admin.bootstrap(
                "admin@example.test", "expected", "long-password"
            )
        )
