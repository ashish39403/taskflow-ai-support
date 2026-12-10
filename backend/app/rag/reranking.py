"""Reranker boundary with an explicit, observable deterministic fallback."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Protocol

from .models import RetrievalCandidate


class Reranker(Protocol):
    async def rerank(
        self, query: str, candidates: Sequence[RetrievalCandidate], *, top_k: int
    ) -> Sequence[tuple[str, float]]: ...


@dataclass(frozen=True)
class RerankOutcome:
    candidates: tuple[RetrievalCandidate, ...]
    used_fallback: bool
    fallback_reason: str | None = None


class RerankerConfigurationError(ValueError):
    """Raised when the configured third-party reranker contract is incomplete."""


class DeterministicReranker:
    """Approved fallback: retain validated fused rank order."""

    async def rerank(
        self, _query: str, candidates: Sequence[RetrievalCandidate], *, top_k: int
    ) -> Sequence[tuple[str, float]]:
        return tuple(
            (candidate.chunk_id, float(len(candidates) - position))
            for position, candidate in enumerate(candidates[:top_k])
        )


class RerankerService:
    def __init__(
        self,
        reranker: Reranker | None = None,
        *,
        fallback: Reranker | None = None,
    ) -> None:
        self._reranker = reranker
        self._fallback = fallback or DeterministicReranker()

    async def rerank(
        self,
        query: str,
        candidates: Sequence[RetrievalCandidate],
        *,
        top_k: int = 8,
    ) -> RerankOutcome:
        if not candidates:
            return RerankOutcome((), used_fallback=False)
        if self._reranker is None:
            ranked = await self._fallback.rerank(query, candidates, top_k=top_k)
            return RerankOutcome(
                _apply_scores(candidates, ranked),
                used_fallback=True,
                fallback_reason="reranker_not_configured",
            )
        try:
            ranked = await self._reranker.rerank(query, candidates, top_k=top_k)
            return RerankOutcome(_apply_scores(candidates, ranked), used_fallback=False)
        except Exception as exc:  # noqa: BLE001
            ranked = await self._fallback.rerank(query, candidates, top_k=top_k)
            return RerankOutcome(
                _apply_scores(candidates, ranked),
                used_fallback=True,
                fallback_reason=type(exc).__name__,
            )


def _apply_scores(
    candidates: Sequence[RetrievalCandidate], ranked: Sequence[tuple[str, float]]
) -> tuple[RetrievalCandidate, ...]:
    by_id = {candidate.chunk_id: candidate for candidate in candidates}
    result: list[RetrievalCandidate] = []
    for rank, (chunk_id, score) in enumerate(ranked, start=1):
        candidate = by_id.get(chunk_id)
        if candidate is not None:
            result.append(replace(candidate, rerank_score=score, rank=rank))
    return tuple(result)
