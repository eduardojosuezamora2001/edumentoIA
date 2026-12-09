from decimal import Decimal
from functools import lru_cache
from typing import Self
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    app_env: str = "local"
    database_url: str | None = Field(default=None, repr=False)
    supabase_url: str | None = None
    supabase_publishable_key: str | None = None
    supabase_storage_secret_key: SecretStr | None = None
    classroom_storage_bucket: str = "classroom-private"
    enrollment_activation_origin: str | None = None
    enrollment_activation_secret: SecretStr | None = None
    enrollment_smtp_host: str | None = None
    enrollment_smtp_port: int = 465
    enrollment_smtp_username: str | None = None
    enrollment_smtp_password: SecretStr | None = None
    enrollment_email_from: str | None = None
    transfer_pilot_institutions: set[UUID] = Field(default_factory=set)
    curriculum_storage_bucket: str = "curriculum-private"
    ai_api_url: str | None = None
    ai_api_key: SecretStr | None = None
    ai_embedding_api_url: str | None = None
    ai_embedding_api_key: SecretStr | None = None
    ai_embedding_model: str = ""
    ai_chat_model: str = ""
    rag_daily_calls: int = Field(default=100, ge=1, le=10000)
    rag_daily_tokens: int = Field(default=2000000, ge=20000)
    rag_distance_threshold: float = Field(default=0.35, gt=0, lt=2)
    document_max_pages: int = Field(default=500, ge=1, le=2000)
    document_max_bytes: int = Field(
        default=30 * 1024 * 1024, ge=1024, le=100 * 1024 * 1024
    )
    ocr_command: str | None = None
    ai_input_cost_per_million_usd: Decimal | None = Field(default=None, ge=0)
    ai_output_cost_per_million_usd: Decimal | None = Field(default=None, ge=0)
    monitoring_event_retention_days: int | None = Field(default=None, ge=1, le=3650)
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    # Base URL of the n8n webhooks, e.g. http://localhost:5678/webhook. Optional.
    n8n_webhook_base_url: str | None = None

    @model_validator(mode="after")
    def validate_cors_origins(self) -> Self:
        for origin in self.cors_origins:
            try:
                parsed = urlsplit(origin)
                port = parsed.port
                valid = (
                    parsed.scheme in ("http", "https")
                    and origin == f"{parsed.scheme}://{parsed.netloc}"
                    and bool(parsed.hostname)
                    and parsed.username is None
                    and parsed.password is None
                    and (port is None or port > 0)
                    and not any(
                        character in "*\\,%"
                        or ord(character) <= 32
                        or ord(character) >= 127
                        for character in origin
                    )
                )
            except ValueError:
                valid = False
            if not valid:
                raise ValueError("CORS_ORIGINS must contain exact HTTP(S) origins")
            if self.app_env != "local" and parsed.scheme != "https":
                raise ValueError(
                    "CORS_ORIGINS requires HTTPS outside local development"
                )
        return self

    @field_validator("ai_embedding_model", "ai_chat_model")
    @classmethod
    def reject_credentials_as_models(cls, value: str) -> str:
        if value.startswith(("sk-", "sb_secret_")):
            raise ValueError(
                "Model settings must contain a model identifier, never an API key"
            )
        return value

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str | None) -> str | None:
        if value is not None and value.startswith("postgresql://"):
            value = value.replace("postgresql://", "postgresql+psycopg://", 1)
        if value is not None and not value.startswith("postgresql+psycopg://"):
            raise ValueError("DATABASE_URL must use PostgreSQL via psycopg")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
