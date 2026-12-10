"""Pinecone provider boundary for Taskflow retrieval.

The adapter is intentionally small at this stage. It validates configuration
and creates clients lazily; ingestion and search behavior will be added behind
this boundary after the provider smoke test confirms the selected Documents
API methods.
"""

from typing import Any

from backend.app.config import Settings


class PineconeConfigurationError(RuntimeError):
    """Raised when Pinecone is requested without complete configuration."""


def validate_pinecone_credentials(settings: Settings) -> None:
    """Validate credentials for account-level Pinecone operations."""

    if not settings.pinecone_api_key:
        raise PineconeConfigurationError(
            "Pinecone configuration is incomplete: PINECONE_API_KEY"
        )


def validate_pinecone_settings(settings: Settings) -> None:
    """Fail closed when an index operation lacks complete configuration."""

    missing: list[str] = []
    if not settings.pinecone_index_name:
        missing.append("PINECONE_INDEX_NAME")
    if not settings.pinecone_namespace:
        missing.append("PINECONE_NAMESPACE")
    if missing:
        raise PineconeConfigurationError(
            "Pinecone configuration is incomplete: " + ", ".join(missing)
        )


def create_pinecone_client(settings: Settings) -> Any:
    """Create a Pinecone SDK client without connecting during app import."""

    validate_pinecone_credentials(settings)
    from pinecone import Pinecone

    return Pinecone(api_key=settings.pinecone_api_key.get_secret_value())


def get_pinecone_index(settings: Settings) -> Any:
    """Return the configured index handle after local validation."""

    validate_pinecone_settings(settings)
    client = create_pinecone_client(settings)
    return client.Index(settings.pinecone_index_name)
