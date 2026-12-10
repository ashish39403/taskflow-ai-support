import pytest
from pydantic import ValidationError

from backend.app.config import Settings, _asyncpg_url


def test_postgresql_url_is_normalized_for_asyncpg() -> None:
    settings = Settings(database_url="postgresql://user:pass@example/db")
    assert settings.database_url_for_app().startswith("postgresql+asyncpg://")


def test_neon_libpq_tls_parameters_are_normalized_for_asyncpg() -> None:
    normalized = _asyncpg_url(
        "postgresql://user:pass@example/db?sslmode=require&channel_binding=require"
    )

    assert normalized.startswith("postgresql+asyncpg://")
    assert "ssl=require" in normalized
    assert "sslmode" not in normalized
    assert "channel_binding" not in normalized


def test_migrations_require_a_direct_url() -> None:
    settings = Settings(
        database_url="postgresql://user:pass@example/db",
        database_url_unpooled=None,
    )
    with pytest.raises(RuntimeError, match="DATABASE_URL_UNPOOLED"):
        settings.database_url_for_migrations()


def test_missing_cognito_config_fails_closed() -> None:
    settings = Settings(cognito_region=None, cognito_user_pool_id=None)
    with pytest.raises(RuntimeError, match="Cognito"):
        _ = settings.cognito_issuer


def test_gmail_poll_interval_defaults_to_ten_seconds() -> None:
    assert Settings(_env_file=None).gmail_poll_interval_seconds == 10
    assert Settings(gmail_poll_interval_seconds=10).gmail_poll_interval_seconds == 10
    with pytest.raises(ValidationError):
        Settings(gmail_poll_interval_seconds=9)
