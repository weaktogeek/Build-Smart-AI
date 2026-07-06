"""Application configuration for BuildSmart AI.

All configuration is sourced from environment variables (optionally loaded
from a local ``.env`` file). Nothing is hardcoded, and no secret ever has a
non-empty default value — see ``.env.example`` for the full list of
supported variables.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Project root: two levels up from this file (config/settings.py -> repo root).
PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Strongly typed, environment-driven application settings.

    Field env var names deliberately mix two conventions:

    * ``GOOGLE_API_KEY`` / ``GOOGLE_GENAI_USE_VERTEXAI`` use the exact
      names expected by the underlying Google ADK / Gen AI SDKs, so the
      SDKs can also pick them up directly without any BuildSmart-specific
      translation layer.
    * Everything specific to this application is prefixed with
      ``BUILDSMART_`` to avoid colliding with unrelated environment
      variables on the host machine.
    """

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Google ADK / Gemini credentials -----------------------------------
    google_api_key: SecretStr = Field(
        default=SecretStr(""),
        validation_alias="GOOGLE_API_KEY",
        description="API key for Google Gemini models used by ADK agents.",
    )
    google_genai_use_vertexai: bool = Field(
        default=False,
        validation_alias="GOOGLE_GENAI_USE_VERTEXAI",
        description="If True, route Gen AI calls through Vertex AI instead of the Gemini Developer API.",
    )
    model_name: str = Field(
        default="gemini-2.0-flash",
        validation_alias="BUILDSMART_MODEL_NAME",
        description="Gemini model used by all BuildSmart AI agents.",
    )

    # --- Filesystem / workspace ---------------------------------------------
    workspace_dir: Path = Field(
        default=PROJECT_ROOT,
        validation_alias="BUILDSMART_WORKSPACE_DIR",
        description="Root directory the MCP filesystem server is restricted to.",
    )
    sample_reports_dir: Path = Field(
        default=PROJECT_ROOT / "sample_reports",
        validation_alias="BUILDSMART_SAMPLE_REPORTS_DIR",
    )
    uploads_dir: Path = Field(
        default=PROJECT_ROOT / "uploads",
        validation_alias="BUILDSMART_UPLOADS_DIR",
    )
    output_dir: Path = Field(
        default=PROJECT_ROOT / "output",
        validation_alias="BUILDSMART_OUTPUT_DIR",
    )

    # --- Upload security ------------------------------------------------------
    max_upload_mb: int = Field(
        default=10,
        gt=0,
        validation_alias="BUILDSMART_MAX_UPLOAD_MB",
        description="Maximum accepted upload size, in megabytes.",
    )
    allowed_extensions: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [".txt", ".md", ".pdf", ".docx"],
        validation_alias="BUILDSMART_ALLOWED_EXTENSIONS",
        description="Whitelisted file extensions for uploaded reports.",
    )

    # --- Logging --------------------------------------------------------------
    log_level: str = Field(
        default="INFO",
        validation_alias="BUILDSMART_LOG_LEVEL",
    )

    @field_validator("allowed_extensions", mode="before")
    @classmethod
    def _parse_allowed_extensions(cls, value: object) -> list[str]:
        """Allow ``BUILDSMART_ALLOWED_EXTENSIONS`` to be a comma-separated string."""
        if isinstance(value, str):
            items = [item.strip().lower() for item in value.split(",") if item.strip()]
            return [item if item.startswith(".") else f".{item}" for item in items]
        return value  # type: ignore[return-value]

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, value: str) -> str:
        normalized = value.upper()
        valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if normalized not in valid_levels:
            raise ValueError(f"log_level must be one of {sorted(valid_levels)}, got {value!r}")
        return normalized

    def ensure_directories(self) -> None:
        """Create the runtime directories this app writes to, if missing."""
        for directory in (self.sample_reports_dir, self.uploads_dir, self.output_dir):
            directory.mkdir(parents=True, exist_ok=True)

    def has_valid_api_key(self) -> bool:
        """Whether a (non-empty) Google API key has been configured."""
        return bool(self.google_api_key.get_secret_value().strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide cached :class:`Settings` instance.

    Also mirrors the Google credentials into ``os.environ``. Pydantic
    settings loads ``.env`` into this object only - it never touches the
    real process environment - but the underlying ``google-genai`` SDK
    reads ``GOOGLE_API_KEY`` / ``GOOGLE_GENAI_USE_VERTEXAI`` straight from
    ``os.environ`` itself. Without this, a key defined only in ``.env``
    (as opposed to a real shell/OS env var) is invisible to the SDK even
    though ``Settings`` picked it up fine.
    """
    settings = Settings()
    os.environ.setdefault("GOOGLE_API_KEY", settings.google_api_key.get_secret_value())
    os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", str(settings.google_genai_use_vertexai))
    return settings
