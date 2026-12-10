"""Small immutable contracts shared by ingestion, indexing, and retrieval."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass(frozen=True)
class SourceDocument:
    document_id: str
    title: str
    source_file: str
    version: str
    effective_date: str | None
    visibility: str
    normalized_text: str
    content_checksum: str
    document_version: str
    sections: tuple[tuple[str, int, str], ...]


@dataclass(frozen=True)
class ChunkRecord:
    document_id: str
    chunk_id: str
    source_file: str
    document_title: str
    section_heading: str
    heading_level: int
    chunk_position: int
    document_version: str
    content_checksum: str
    visibility: str
    body: str
    ingestion_run_id: str
    ingested_at: datetime
    embedding_profile: str
    topic_category: str | None = None
    page_number: int | None = None

    def metadata(self) -> dict[str, Any]:
        """Return Pinecone-safe scalar metadata, excluding the body text."""

        metadata = {
            "document_id": self.document_id,
            "chunk_id": self.chunk_id,
            "source_file": self.source_file,
            "document_title": self.document_title,
            "section_heading": self.section_heading,
            "heading_level": self.heading_level,
            "chunk_position": self.chunk_position,
            "page_number": self.page_number,
            "document_version": self.document_version,
            "content_checksum": self.content_checksum,
            "topic_category": self.topic_category,
            "visibility": self.visibility,
            "ingestion_run_id": self.ingestion_run_id,
            "ingested_at": self.ingested_at.isoformat(),
            "embedding_profile": self.embedding_profile,
            "body": self.body,
        }
        return {key: value for key, value in metadata.items() if value is not None}


@dataclass(frozen=True)
class RetrievalCandidate:
    chunk_id: str
    text: str
    metadata: dict[str, Any]
    dense_score: float | None = None
    lexical_score: float | None = None
    fused_score: float = 0.0
    rerank_score: float | None = None
    rank: int = 0

    @property
    def source_id(self) -> str:
        return str(self.metadata.get("document_id", ""))


@dataclass(frozen=True)
class SourceReference:
    source_id: str
    chunk_id: str
    source_file: str
    section: str
    document_version: str
    rank: int


@dataclass(frozen=True)
class ContextEnvelope:
    query: str
    evidence: tuple[RetrievalCandidate, ...]
    source_references: tuple[SourceReference, ...]
    constraints: dict[str, Any] = field(
        default_factory=lambda: {
            "visibility": "customer_safe_only",
            "must_escalate": False,
        }
    )

    @property
    def has_evidence(self) -> bool:
        return bool(self.evidence)


def utc_now() -> datetime:
    return datetime.now(UTC)
