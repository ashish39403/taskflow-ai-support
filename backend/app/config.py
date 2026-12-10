"""Typed application configuration with safe, optional provider settings."""

from functools import lru_cache
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration.

    Provider credentials stay optional during local development so the API can
    boot for health checks and contract tests. Provider-specific services must
    fail closed when their required settings are missing.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "taskflow-support-api"
    app_env: str = "development"
    log_level: str = "INFO"
    automation_mode: str = Field(default="dry_run", validation_alias="AUTOMATION_MODE")
    frontend_origin: str = "http://localhost:5173"

    database_url: str | None = None
    database_url_unpooled: str | None = None

    cognito_region: str | None = None
    cognito_user_pool_id: str | None = None
    cognito_app_client_id: str | None = None
    cognito_authorized_admin_sub: str | None = None

    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None
    google_refresh_token: SecretStr | None = None
    gmail_support_email: str | None = None
    gmail_poll_interval_seconds: int = Field(default=10, ge=10, le=30)
    gmail_sync_max_messages: int = Field(default=100, ge=1, le=1000)

    anthropic_api_key: SecretStr | None = None
    anthropic_model: str | None = None
    embedding_api_key: SecretStr | None = None
    embedding_base_url: str | None = None
    embedding_model: str | None = None
    embedding_dimensions: int | None = Field(default=None, gt=0)
    reranker_api_key: SecretStr | None = None
    reranker_base_url: str | None = None
    reranker_model: str | None = None
    reranker_endpoint: str | None = None
    pinecone_api_key: SecretStr | None = None
    pinecone_index_name: str | None = None
    pinecone_namespace: str = "taskflow-kb-v1"
    langfuse_public_key: str | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_base_url: str | None = None

    def database_url_for_app(self) -> str:
        """Return the pooled application URL or fail with a safe message."""

        if not self.database_url:
            raise RuntimeError("DATABASE_URL is required for database operations")
        return _asyncpg_url(self.database_url)

    def database_url_for_migrations(self) -> str:
        """Return the direct migration URL or fail closed."""

        if not self.database_url_unpooled:
            raise RuntimeError("DATABASE_URL_UNPOOLED is required for migrations")
        return _asyncpg_url(self.database_url_unpooled)

    @property
    def cognito_issuer(self) -> str:
        if not self.cognito_region or not self.cognito_user_pool_id:
            raise RuntimeError("Cognito region and user pool ID are required")
        return f"https://cognito-idp.{self.cognito_region}.amazonaws.com/{self.cognito_user_pool_id}"

    @property
    def frontend_origins(self) -> list[str]:
        """Return the explicitly configured browser origin plus safe dev aliases.

        Windows developers commonly open the same Vite server as either
        ``localhost`` or ``127.0.0.1``.  Keep production strict while allowing
        both loopback spellings in development so a browser preflight cannot
        fail solely because of hostname resolution.
        """

        origin = self.frontend_origin.rstrip("/")
        origins = [origin]
        if self.app_env.lower() in {"development", "dev", "test"}:
            parsed = urlsplit(origin)
            if parsed.scheme in {"http", "https"} and parsed.hostname in {
                "localhost",
                "127.0.0.1",
            }:
                for hostname in ("localhost", "127.0.0.1"):
                    alias = parsed._replace(netloc=hostname + (f":{parsed.port}" if parsed.port else ""))
                    origins.append(urlunsplit(alias).rstrip("/"))
        return list(dict.fromkeys(origins))

    @property
    def cognito_jwks_url(self) -> str:
        return f"{self.cognito_issuer}/.well-known/jwks.json"


def _asyncpg_url(url: str) -> str:
    """Normalize a Postgres URL for SQLAlchemy's asyncpg dialect."""

    if url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url.removeprefix("postgresql://")
    elif not url.startswith("postgresql+asyncpg://"):
        raise RuntimeError("DATABASE_URL must use the postgresql scheme")

    parsed = urlsplit(url)
    query = parse_qsl(parsed.query, keep_blank_values=True)
    normalized_query: list[tuple[str, str]] = []
    sslmode: str | None = None
    for key, value in query:
        if key == "sslmode":
            sslmode = value
        elif key == "channel_binding":
            # libpq/Neon connection URLs may include this parameter, but it is
            # not an asyncpg.connect keyword. asyncpg handles TLS negotiation.
            continue
        else:
            normalized_query.append((key, value))
    if sslmode is not None and not any(key == "ssl" for key, _ in query):
        normalized_query.append(("ssl", sslmode))

    return urlunsplit(
        parsed._replace(query=urlencode(normalized_query, doseq=True))
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
