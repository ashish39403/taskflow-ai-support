import pytest

from backend.app.config import Settings
from backend.app.integrations.pinecone import (
    PineconeConfigurationError,
    validate_pinecone_credentials,
    validate_pinecone_settings,
)


def test_pinecone_settings_are_complete() -> None:
    settings = Settings(
        pinecone_api_key="test-key",
        pinecone_index_name="taskflow-kb",
        pinecone_namespace="taskflow-kb-v1",
    )

    validate_pinecone_settings(settings)


def test_pinecone_settings_fail_closed_without_key() -> None:
    settings = Settings(pinecone_api_key=None, pinecone_index_name="taskflow-kb")

    with pytest.raises(PineconeConfigurationError, match="PINECONE_API_KEY"):
        validate_pinecone_credentials(settings)


def test_pinecone_index_settings_fail_closed_without_index_name() -> None:
    settings = Settings(
        pinecone_api_key="test-key",
        pinecone_index_name=None,
    )

    with pytest.raises(PineconeConfigurationError, match="PINECONE_INDEX_NAME"):
        validate_pinecone_settings(settings)


def test_pinecone_namespace_has_safe_default() -> None:
    settings = Settings()

    assert settings.pinecone_namespace == "taskflow-kb-v1"
