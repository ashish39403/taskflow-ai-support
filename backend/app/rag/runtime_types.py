"""Tiny telemetry contract kept separate from provider implementations."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SearchTelemetry:
    query: str
    retrieved_count: int
    selected_count: int
    reranker_fallback: bool
    insufficient_evidence: bool
    source_ids: tuple[str, ...]
