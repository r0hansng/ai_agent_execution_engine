"""Single source of truth for application configuration.

All settings come from environment variables (and an optional repository-root
``.env`` file). Nothing else in the codebase reads ``os.environ`` directly.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# backend/app/core/config.py -> parents[2] == backend/, parents[3] == repo root.
_BACKEND_DIR = Path(__file__).resolve().parents[2]
_REPO_ROOT = _BACKEND_DIR.parent
_ENV_FILE = _REPO_ROOT / ".env"


class Settings(BaseSettings):
    """Typed runtime configuration."""

    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Runtime / logging -------------------------------------------------
    app_env: Literal["development", "test", "production"] = "development"
    app_debug: bool = False
    log_level: str = "INFO"

    # --- Database ----------------------------------------------------------
    database_url: str = "postgresql+asyncpg://agent_user:agent_pass@localhost:5432/agent_engine"
    test_database_url: str | None = (
        "postgresql+asyncpg://agent_user:agent_pass@localhost:5432/agent_engine_test"
    )

    # --- Auth --------------------------------------------------------------
    jwt_secret_key: str = "dev-only-insecure-secret-change-me-0123456789abcdef"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    jwt_issuer: str = "ai-agent-execution-engine"
    jwt_audience: str = "ai-agent-execution-engine-users"
    auth_cookie_name: str = "access_token"
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    # --- CORS --------------------------------------------------------------
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )

    # --- LLM ---------------------------------------------------------------
    llm_provider: Literal["openai", "fake"] = "openai"
    openai_api_key: str | None = None
    openai_base_url: str | None = None
    openai_default_model: str = "gpt-4o-mini"
    allowed_models: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["gpt-4o-mini", "gpt-4.1-mini", "gpt-4o"]
    )

    # --- Guardrails / limits ----------------------------------------------
    max_agent_iterations_limit: int = 15
    max_execution_timeout_seconds: int = 120
    max_tool_timeout_seconds: int = 30
    max_tool_output_chars: int = 8000
    max_token_budget_limit: int = 50000

    # --- File tool sandbox -------------------------------------------------
    tool_upload_dir: Path = Path("./data/uploads")
    max_upload_file_bytes: int = 262_144

    # --- Docs --------------------------------------------------------------
    enable_openapi_docs: bool | None = None

    # ------------------------------------------------------------------ #
    # Parsing / validation
    # ------------------------------------------------------------------ #
    @field_validator("cors_origins", "allowed_models", mode="before")
    @classmethod
    def _split_csv(cls, value: object) -> object:
        """Accept comma-separated strings for list settings."""
        if value is None:
            return value
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @model_validator(mode="after")
    def _production_safety(self) -> Settings:
        """Refuse to boot in production with insecure defaults."""
        if self.app_env != "production":
            return self

        secret = self.jwt_secret_key
        if len(secret) < 32 or "replace-with" in secret or secret.startswith("dev-only"):
            raise ValueError(
                "JWT_SECRET_KEY must be a strong, non-placeholder value (>=32 chars) "
                "when APP_ENV=production."
            )
        if not self.cors_origins or "*" in self.cors_origins:
            raise ValueError(
                "CORS_ORIGINS must be an explicit origin list in production; "
                "'*' is incompatible with credentialed cookies."
            )
        if self.cookie_samesite == "none" and not self.cookie_secure:
            raise ValueError("COOKIE_SECURE must be true when COOKIE_SAMESITE=none.")
        return self

    # ------------------------------------------------------------------ #
    # Derived helpers
    # ------------------------------------------------------------------ #
    @property
    def docs_enabled(self) -> bool:
        if self.enable_openapi_docs is not None:
            return self.enable_openapi_docs
        return self.app_env != "production"

    @property
    def cookie_secure_effective(self) -> bool:
        # Production always sends the cookie over HTTPS only.
        return True if self.app_env == "production" else self.cookie_secure

    @property
    def upload_dir_resolved(self) -> Path:
        """Absolute upload root (relative paths resolve against backend/)."""
        path = self.tool_upload_dir
        if not path.is_absolute():
            path = _BACKEND_DIR / path
        return path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide cached settings instance."""
    return Settings()
