"""Tests for config.settings — the foundation every later phase depends on."""

from __future__ import annotations

from config.settings import Settings


def test_default_settings_load_without_env_file() -> None:
    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.model_name == "gemini-2.0-flash"
    assert settings.max_upload_mb == 10
    assert settings.allowed_extensions == [".txt", ".md", ".pdf", ".docx"]
    assert settings.log_level == "INFO"
    assert settings.has_valid_api_key() is False


def test_allowed_extensions_parsed_from_comma_separated_string() -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        BUILDSMART_ALLOWED_EXTENSIONS="txt, .md ,PDF",
    )

    assert settings.allowed_extensions == [".txt", ".md", ".pdf"]


def test_invalid_log_level_is_rejected() -> None:
    import pytest

    with pytest.raises(ValueError):
        Settings(_env_file=None, BUILDSMART_LOG_LEVEL="NOT_A_LEVEL")  # type: ignore[call-arg]


def test_has_valid_api_key_reflects_configured_key() -> None:
    settings = Settings(_env_file=None, GOOGLE_API_KEY="test-key-123")  # type: ignore[call-arg]

    assert settings.has_valid_api_key() is True
