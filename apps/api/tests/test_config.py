import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_postgres_url_uses_async_psycopg_without_exposing_invalid_input():
    settings = Settings(
        _env_file=None,
        database_url="postgresql://user:fake-secret@localhost/test",
    )
    assert settings.database_url == (
        "postgresql+psycopg://user:fake-secret@localhost/test"
    )

    with pytest.raises(ValidationError) as exc:
        Settings(_env_file=None, database_url="sqlite://fake-secret")
    assert "fake-secret" not in str(exc.value)


def test_model_identifiers_reject_keys_and_settings_hide_database_credentials():
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None, ai_embedding_model="sk-test-placeholder")
    assert "sk-test-placeholder" not in str(error.value)
    settings = Settings(
        _env_file=None, database_url="postgresql://user:fake-secret@localhost/test"
    )
    assert "fake-secret" not in repr(settings)


@pytest.mark.parametrize(
    "origin", ["*", "https://*.example.test", "null", "https://example.test/path"]
)
def test_cors_origins_must_be_exact(origin):
    with pytest.raises(ValidationError, match="exact HTTP"):
        Settings(_env_file=None, app_env="local", cors_origins=[origin])


def test_cors_requires_https_outside_local():
    with pytest.raises(ValidationError, match="requires HTTPS"):
        Settings(
            _env_file=None, app_env="production", cors_origins=["http://localhost:5173"]
        )
    assert Settings(
        _env_file=None, app_env="production", cors_origins=["https://app.example.test"]
    ).cors_origins == ["https://app.example.test"]
