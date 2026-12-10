"""Public read-only schemas for Swagger RAG validation."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class RagSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    top_k: int = Field(default=8, ge=1, le=20)
    include_internal: bool = False
    metadata_filter: dict[str, Any] | None = None


class RagSourceReferenceRead(BaseModel):
    source_id: str
    chunk_id: str
    source_file: str
    section: str
    document_version: str
    rank: int


class RagCandidateRead(BaseModel):
    chunk_id: str
    text: str
    source_id: str
    section: str
    document_version: str
    rank: int
    fused_score: float
    rerank_score: float | None = None


class RagSearchResponse(BaseModel):
    original_query: str
    normalized_query: str
    rewrite_required: bool
    candidates: list[RagCandidateRead]
    sources: list[RagSourceReferenceRead]
    reranker_fallback: bool
    reranker_fallback_reason: str | None = None
    insufficient_evidence: bool
    generated_at: datetime


class RagAnswerResponse(BaseModel):
    original_query: str
    normalized_query: str
    answer: str
    abstained: bool
    reason: str | None = None
    source_references: list[RagSourceReferenceRead]
    generated_at: datetime
