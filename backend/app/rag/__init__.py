"""Taskflow's independently testable retrieval and grounding boundary."""

from .ingestion import build_corpus, chunk_document, clean_markdown
from .lexical import CorpusLexicalIndex
from .models import ChunkRecord, ContextEnvelope, SourceDocument
from .reranking import RerankerService, RerankOutcome
from .retrieval import HybridRetriever, build_context, reciprocal_rank_fusion
from .service import (
    IngestionResult,
    NamespacePromotionPlan,
    build_promotion_plan,
    staging_namespace,
)

__all__ = [
    "ChunkRecord",
    "ContextEnvelope",
    "CorpusLexicalIndex",
    "HybridRetriever",
    "IngestionResult",
    "NamespacePromotionPlan",
    "RerankOutcome",
    "RerankerService",
    "SourceDocument",
    "build_context",
    "build_corpus",
    "build_promotion_plan",
    "chunk_document",
    "clean_markdown",
    "reciprocal_rank_fusion",
    "staging_namespace",
]
