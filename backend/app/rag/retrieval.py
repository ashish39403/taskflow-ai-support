"""Hybrid retrieval, RRF fusion, and bounded source-aware context selection."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any, Protocol

from .models import ContextEnvelope, RetrievalCandidate, SourceReference


class QueryEmbedder(Protocol):
    async def embed_texts(self, texts: Sequence[str]) -> Any: ...


class KnowledgeIndex(Protocol):
    def dense_search(
        self,
        vector: Sequence[float],
        *,
        top_k: int,
        filter: Mapping[str, Any] | None = None,
    ) -> tuple[RetrievalCandidate, ...]: ...

    def full_text_search(
        self,
        query: str,
        *,
        top_k: int,
        filter: Mapping[str, Any] | None = None,
    ) -> tuple[RetrievalCandidate, ...]: ...


def reciprocal_rank_fusion(
    ranked_lists: Sequence[Sequence[RetrievalCandidate]], *, k: int = 60
) -> tuple[RetrievalCandidate, ...]:
    """Fuse rankings without comparing incompatible raw score scales."""

    if k < 1:
        raise ValueError("RRF k must be positive")
    by_id: dict[str, RetrievalCandidate] = {}
    fused_scores: dict[str, float] = {}
    for ranked in ranked_lists:
        for rank, candidate in enumerate(ranked, start=1):
            by_id.setdefault(candidate.chunk_id, candidate)
            fused_scores[candidate.chunk_id] = fused_scores.get(candidate.chunk_id, 0.0) + (
                1 / (k + rank)
            )
    ordered = sorted(
        by_id.values(),
        key=lambda item: (-fused_scores[item.chunk_id], item.chunk_id),
    )
    return tuple(
        replace(candidate, fused_score=fused_scores[candidate.chunk_id], rank=rank)
        for rank, candidate in enumerate(ordered, start=1)
    )


class HybridRetriever:
    def __init__(
        self,
        index: KnowledgeIndex,
        embedder: QueryEmbedder,
        *,
        lexical_index: Any | None = None,
        dense_top_k: int = 20,
        lexical_top_k: int = 20,
    ) -> None:
        self._index = index
        self._embedder = embedder
        self._lexical_index = lexical_index
        self._dense_top_k = dense_top_k
        self._lexical_top_k = lexical_top_k

    async def retrieve(
        self,
        query: str,
        *,
        metadata_filter: Mapping[str, Any] | None = None,
    ) -> tuple[RetrievalCandidate, ...]:
        if not query.strip():
            raise ValueError("query cannot be empty")
        embedded = await self._embedder.embed_texts([query])
        vector = embedded.vectors[0]
        dense = self._index.dense_search(
            vector, top_k=self._dense_top_k, filter=metadata_filter
        )
        if self._lexical_index is None:
            lexical = self._index.full_text_search(
                query, top_k=self._lexical_top_k, filter=metadata_filter
            )
        else:
            lexical = self._lexical_index.search(
                query, top_k=self._lexical_top_k, filter=metadata_filter
            )
        return reciprocal_rank_fusion((dense, lexical))


def build_context(
    query: str,
    candidates: Sequence[RetrievalCandidate],
    *,
    max_chunks: int = 8,
    max_words: int = 1800,
    customer_safe_only: bool = True,
) -> ContextEnvelope:
    """Select bounded evidence and preserve complete source references."""

    if max_chunks < 1 or max_words < 1:
        raise ValueError("context limits must be positive")
    selected: list[RetrievalCandidate] = []
    references: list[SourceReference] = []
    words = 0
    seen_chunks: set[str] = set()
    for candidate in candidates:
        if candidate.chunk_id in seen_chunks:
            continue
        if customer_safe_only and candidate.metadata.get("visibility") != "public_guidance":
            continue
        candidate_words = len(candidate.text.split())
        if selected and words + candidate_words > max_words:
            break
        selected.append(candidate)
        references.append(
            SourceReference(
                source_id=str(candidate.metadata.get("document_id", "")),
                chunk_id=candidate.chunk_id,
                source_file=str(candidate.metadata.get("source_file", "")),
                section=str(candidate.metadata.get("section_heading", "")),
                document_version=str(candidate.metadata.get("document_version", "")),
                rank=candidate.rank or len(selected),
            )
        )
        seen_chunks.add(candidate.chunk_id)
        words += candidate_words
        if len(selected) >= max_chunks:
            break
    return ContextEnvelope(
        query=query,
        evidence=tuple(selected),
        source_references=tuple(references),
        constraints={
            "visibility": "customer_safe_only" if customer_safe_only else "approved_sources",
            "must_escalate": not bool(selected),
        },
    )
