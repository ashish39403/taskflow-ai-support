"""Official Pinecone SDK adapter for dense and document-search operations."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from pinecone import Pinecone

from backend.app.config import Settings

from .models import ChunkRecord, RetrievalCandidate


class PineconeConfigurationError(ValueError):
    """Raised when Pinecone cannot be used with the active application config."""


@dataclass(frozen=True)
class PineconeHit:
    chunk_id: str
    score: float
    metadata: dict[str, Any]

    def candidate(self, *, dense: bool) -> RetrievalCandidate:
        text = str(self.metadata.get("body", ""))
        return RetrievalCandidate(
            chunk_id=self.chunk_id,
            text=text,
            metadata=self.metadata,
            dense_score=self.score if dense else None,
            lexical_score=None if dense else self.score,
        )


class PineconeKnowledgeIndex:
    """Keep provider details out of retrieval and ingestion logic."""

    def __init__(self, settings: Settings) -> None:
        if not settings.pinecone_api_key or not settings.pinecone_index_name:
            raise PineconeConfigurationError(
                "PINECONE_API_KEY and PINECONE_INDEX_NAME are required"
            )
        self.namespace = settings.pinecone_namespace
        self._client = Pinecone(api_key=settings.pinecone_api_key.get_secret_value())
        self._index = self._client.Index(settings.pinecone_index_name)

    def upsert_chunks(
        self,
        chunks: Sequence[ChunkRecord],
        vectors: Sequence[Sequence[float]],
        *,
        namespace: str | None = None,
    ) -> None:
        if len(chunks) != len(vectors):
            raise ValueError("chunk and vector counts must match")
        records = [
            {
                "id": chunk.chunk_id,
                "values": list(vector),
                "metadata": chunk.metadata(),
            }
            for chunk, vector in zip(chunks, vectors, strict=True)
        ]
        self._index.upsert(vectors=records, namespace=namespace or self.namespace)

    def dense_search(
        self,
        vector: Sequence[float],
        *,
        top_k: int = 20,
        filter: Mapping[str, Any] | None = None,
        namespace: str | None = None,
    ) -> tuple[RetrievalCandidate, ...]:
        response = self._index.query(
            namespace=namespace or self.namespace,
            vector=list(vector),
            top_k=top_k,
            include_metadata=True,
            filter=dict(filter) if filter else None,
        )
        matches = _read_field(response, "matches", "matches", ()) or ()
        return tuple(
            PineconeHit(
                chunk_id=str(_read_field(match, "id", "id", "")),
                score=float(_read_field(match, "score", "score", 0.0)),
                metadata=dict(_read_field(match, "metadata", "metadata", {})),
            ).candidate(dense=True)
            for match in matches
        )

    def full_text_search(
        self,
        query: str,
        *,
        top_k: int = 20,
        filter: Mapping[str, Any] | None = None,
        namespace: str | None = None,
    ) -> tuple[RetrievalCandidate, ...]:
        """Use Pinecone's current document search API for lexical retrieval.

        If the deployed index does not expose document search, the adapter
        fails explicitly so the caller can report a visible fallback rather
        than silently labeling dense results as hybrid results.
        """

        response = self._index.search(
            namespace=namespace or self.namespace,
            query={"inputs": {"text": query}},
            top_k=top_k,
            fields=["body", "document_id", "document_version", "source_file", "section_heading"],
            filter=dict(filter) if filter else None,
        )
        hits = _read_field(response, "result", "result", {}) or {}
        records = _read_field(hits, "hits", "hits", ()) or ()
        return tuple(
            PineconeHit(
                chunk_id=str(_read_field(record, "_id", "_id", "")),
                score=float(_read_field(record, "_score", "_score", 0.0)),
                metadata=dict(_read_field(record, "fields", "fields", {})),
            ).candidate(dense=False)
            for record in records
        )

    def delete_ids(self, ids: Sequence[str], *, namespace: str | None = None) -> None:
        if ids:
            self._index.delete(ids=list(ids), namespace=namespace or self.namespace)

    def list_ids(self, *, prefix: str | None = None, namespace: str | None = None) -> tuple[str, ...]:
        """List IDs for safe stale-record reconciliation, page by page."""

        ids: list[str] = []
        pages = self._index.list(
            prefix=prefix,
            namespace=namespace or self.namespace,
        )
        for page in pages:
            values = getattr(page, "vectors", None)
            if values is None and isinstance(page, dict):
                values = page.get("vectors", [])
            for value in values or []:
                identifier = getattr(value, "id", None)
                if identifier is None and isinstance(value, dict):
                    identifier = value.get("id")
                if identifier:
                    ids.append(str(identifier))
        return tuple(ids)

    def delete_prefix(self, prefix: str, *, namespace: str | None = None) -> int:
        """Delete only records selected by a deterministic ID prefix."""

        ids = self.list_ids(prefix=prefix, namespace=namespace)
        self.delete_ids(ids, namespace=namespace)
        return len(ids)


def _read_field(value: object, attribute: str, key: str, default: Any) -> Any:
    """Read SDK objects and dict responses without assuming a non-empty result."""

    attribute_value = getattr(value, attribute, None)
    if attribute_value is not None:
        return attribute_value
    if isinstance(value, Mapping):
        return value.get(key, default)
    return default
