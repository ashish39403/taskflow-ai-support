"""Provider-backed ingestion orchestration with explicit validation."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from uuid import uuid4

from backend.app.config import Settings

from .embeddings import OpenAICompatibleEmbeddings
from .ingestion import build_corpus, chunk_document
from .pinecone import PineconeKnowledgeIndex


@dataclass(frozen=True)
class IngestionResult:
    run_id: str
    namespace: str
    document_count: int
    chunk_count: int
    embedding_dimension: int
    validation_hit_count: int


@dataclass(frozen=True)
class NamespacePromotionPlan:
    active_namespace: str
    candidate_namespace: str
    requires_operator_approval: bool = True


def staging_namespace(active_namespace: str, run_id: str) -> str:
    """Build a deterministic operator-visible staging namespace."""

    safe_run_id = "".join(char for char in run_id.lower() if char.isalnum() or char in "-_")
    return f"{active_namespace}__staging__{safe_run_id}"[:120]


def build_promotion_plan(active_namespace: str, candidate_namespace: str) -> NamespacePromotionPlan:
    if not active_namespace or not candidate_namespace:
        raise ValueError("active and candidate namespaces are required")
    if active_namespace == candidate_namespace:
        raise ValueError("candidate namespace must differ from active namespace")
    return NamespacePromotionPlan(active_namespace, candidate_namespace)


async def ingest_corpus_to_pinecone(
    settings: Settings,
    corpus_root: Path,
    *,
    namespace: str | None = None,
    ingestion_run_id: str | None = None,
    embedding_batch_size: int = 32,
) -> IngestionResult:
    """Embed, upsert, and validate a corpus without changing active config."""

    run_id = ingestion_run_id or str(uuid4())
    documents = build_corpus(corpus_root, ingestion_run_id=run_id)
    chunks = tuple(
        chunk
        for document in documents
        for chunk in chunk_document(
            document,
            ingestion_run_id=run_id,
            embedding_profile="pending",
        )
    )
    embedder = OpenAICompatibleEmbeddings(settings, batch_size=embedding_batch_size)
    batch = await embedder.embed_chunks(chunks)
    enriched_chunks = tuple(
        replace(chunk, embedding_profile=batch.profile)
        for chunk in chunks
    )
    target_namespace = namespace or staging_namespace(settings.pinecone_namespace, run_id)
    index = PineconeKnowledgeIndex(settings)
    index.upsert_chunks(enriched_chunks, batch.vectors, namespace=target_namespace)
    validation_hits = index.dense_search(
        batch.vectors[0], top_k=1, namespace=target_namespace
    )
    if not validation_hits or validation_hits[0].chunk_id != enriched_chunks[0].chunk_id:
        raise RuntimeError("Pinecone validation query did not return the first staged chunk")
    return IngestionResult(
        run_id=run_id,
        namespace=target_namespace,
        document_count=len(documents),
        chunk_count=len(enriched_chunks),
        embedding_dimension=batch.dimension,
        validation_hit_count=len(validation_hits),
    )
