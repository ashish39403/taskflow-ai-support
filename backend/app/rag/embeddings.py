"""OpenAI-compatible dense embedding adapter with strict response validation."""

from __future__ import annotations

import hashlib
import math
from collections.abc import Sequence
from dataclasses import dataclass

from openai import AsyncOpenAI

from backend.app.config import Settings

from .models import ChunkRecord


class EmbeddingConfigurationError(ValueError):
    """Raised when an embedding contract is missing or inconsistent."""


class EmbeddingResponseError(ValueError):
    """Raised when a provider response cannot be safely indexed."""


@dataclass(frozen=True)
class EmbeddingBatch:
    vectors: tuple[tuple[float, ...], ...]
    model: str
    dimension: int
    profile: str


def embedding_profile(*, model: str, base_url: str | None, dimension: int) -> str:
    """Build a non-secret fingerprint for index compatibility checks."""

    normalized_base = (base_url or "").rstrip("/")
    raw = f"{model}|{normalized_base}|{dimension}|cosine"
    return f"{model}-{hashlib.sha256(raw.encode()).hexdigest()[:12]}"


class OpenAICompatibleEmbeddings:
    def __init__(
        self,
        settings: Settings,
        *,
        batch_size: int = 32,
        timeout_seconds: float = 30.0,
    ) -> None:
        if not settings.embedding_api_key or not settings.embedding_model:
            raise EmbeddingConfigurationError(
                "EMBEDDING_API_KEY and EMBEDDING_MODEL are required"
            )
        if batch_size < 1:
            raise ValueError("batch_size must be positive")
        self._settings = settings
        self._batch_size = batch_size
        self._client = AsyncOpenAI(
            api_key=settings.embedding_api_key.get_secret_value(),
            base_url=settings.embedding_base_url,
            timeout=timeout_seconds,
        )

    @property
    def profile(self) -> str:
        dimension = self._settings.embedding_dimensions
        if dimension is None:
            raise EmbeddingConfigurationError(
                "EMBEDDING_DIMENSIONS is required for index compatibility"
            )
        return embedding_profile(
            model=self._settings.embedding_model or "",
            base_url=self._settings.embedding_base_url,
            dimension=dimension,
        )

    async def embed_texts(self, texts: Sequence[str]) -> EmbeddingBatch:
        if not texts or any(not text.strip() for text in texts):
            raise EmbeddingResponseError("embedding input cannot contain empty text")
        vectors: list[tuple[float, ...]] = []
        expected_dimension = self._settings.embedding_dimensions
        for offset in range(0, len(texts), self._batch_size):
            request: dict[str, object] = {
                "model": self._settings.embedding_model or "",
                "input": list(texts[offset : offset + self._batch_size]),
            }
            if self._settings.embedding_dimensions is not None:
                request["dimensions"] = self._settings.embedding_dimensions
            response = await self._client.embeddings.create(**request)
            data = sorted(response.data, key=lambda item: item.index)
            if len(data) != len(texts[offset : offset + self._batch_size]):
                raise EmbeddingResponseError("embedding response count does not match input")
            for item in data:
                vector = tuple(float(value) for value in item.embedding)
                dimension = len(vector)
                if expected_dimension is not None and dimension != expected_dimension:
                    raise EmbeddingResponseError(
                        f"embedding dimension {dimension} does not match configured {expected_dimension}"
                    )
                if dimension == 0 or not all(math.isfinite(value) for value in vector):
                    raise EmbeddingResponseError("embedding contains invalid numeric values")
                vectors.append(vector)
        dimension = len(vectors[0])
        return EmbeddingBatch(
            vectors=tuple(vectors),
            model=self._settings.embedding_model or "",
            dimension=dimension,
            profile=embedding_profile(
                model=self._settings.embedding_model or "",
                base_url=self._settings.embedding_base_url,
                dimension=dimension,
            ),
        )

    async def embed_chunks(self, chunks: Sequence[ChunkRecord]) -> EmbeddingBatch:
        return await self.embed_texts([chunk.body for chunk in chunks])
