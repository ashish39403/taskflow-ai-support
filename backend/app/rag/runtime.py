"""Request-time composition for the read-only RAG boundary."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.app.config import Settings

from .embeddings import OpenAICompatibleEmbeddings
from .ingestion import build_corpus, chunk_document
from .lexical import CorpusLexicalIndex
from .models import ContextEnvelope, RetrievalCandidate
from .observability import RagTraceRecorder
from .pinecone import PineconeKnowledgeIndex
from .query import QueryPlan, build_query_plan
from .reranking import RerankerService, RerankOutcome
from .retrieval import HybridRetriever, build_context
from .runtime_types import SearchTelemetry


@dataclass(frozen=True)
class RagSearchResult:
    plan: QueryPlan
    retrieved: tuple[RetrievalCandidate, ...]
    reranked: RerankOutcome
    context: ContextEnvelope


def default_corpus_root() -> Path:
    return Path(__file__).resolve().parents[3] / "knowledge_base"


async def search_knowledge(
    settings: Settings,
    query: str,
    *,
    top_k: int = 8,
    metadata_filter: dict[str, Any] | None = None,
    customer_safe_only: bool = True,
    corpus_root: Path | None = None,
) -> RagSearchResult:
    plan = build_query_plan(query)
    documents = build_corpus(corpus_root or default_corpus_root())
    chunks = tuple(
        chunk
        for document in documents
        for chunk in chunk_document(document, ingestion_run_id="runtime-query")
    )
    lexical = CorpusLexicalIndex(chunks)
    retriever = HybridRetriever(
        PineconeKnowledgeIndex(settings),
        OpenAICompatibleEmbeddings(settings),
        lexical_index=lexical,
        lexical_top_k=max(top_k, 20),
    )
    retrieved = await retriever.retrieve(
        plan.normalized,
        metadata_filter=metadata_filter,
    )
    reranked = await RerankerService().rerank(
        plan.normalized, retrieved, top_k=top_k
    )
    context = build_context(
        plan.normalized,
        reranked.candidates,
        max_chunks=top_k,
        customer_safe_only=customer_safe_only,
    )
    RagTraceRecorder(settings).record_search(
        SearchTelemetry(
            query=plan.normalized,
            retrieved_count=len(retrieved),
            selected_count=len(context.evidence),
            reranker_fallback=reranked.used_fallback,
            insufficient_evidence=not context.has_evidence,
            source_ids=tuple(
                reference.source_id for reference in context.source_references
            ),
        )
    )
    return RagSearchResult(plan, retrieved, reranked, context)
