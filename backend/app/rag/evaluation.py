"""Small deterministic retrieval baseline over the approved corpus."""

from dataclasses import dataclass
from pathlib import Path

from backend.app.config import Settings

from .embeddings import OpenAICompatibleEmbeddings
from .ingestion import build_corpus, chunk_document
from .lexical import CorpusLexicalIndex
from .pinecone import PineconeKnowledgeIndex
from .retrieval import HybridRetriever


@dataclass(frozen=True)
class EvaluationCase:
    query: str
    expected_document_ids: tuple[str, ...]


@dataclass(frozen=True)
class EvaluationReport:
    cases: int
    hits_at_3: int
    recall_at_3: float
    details: tuple[dict[str, object], ...]


DEFAULT_CASES = (
    EvaluationCase("How much does the Pro plan cost?", ("KB-001",)),
    EvaluationCase("How do I reset my password?", ("KB-004",)),
    EvaluationCase("Can I request a refund?", ("KB-006",)),
    EvaluationCase("How many automation runs are included?", ("KB-001",)),
    EvaluationCase("What should I do about a security incident?", ("KB-010",)),
)


def run_lexical_baseline(
    corpus_root: Path, cases: tuple[EvaluationCase, ...] = DEFAULT_CASES
) -> EvaluationReport:
    documents = build_corpus(corpus_root)
    chunks = tuple(
        chunk
        for document in documents
        for chunk in chunk_document(document, ingestion_run_id="evaluation-baseline")
    )
    index = CorpusLexicalIndex(chunks)
    details: list[dict[str, object]] = []
    hits = 0
    for case in cases:
        results = index.search(case.query, top_k=3)
        ids = tuple(dict.fromkeys(str(result.metadata["document_id"]) for result in results))
        matched = bool(set(ids) & set(case.expected_document_ids))
        hits += int(matched)
        details.append(
            {
                "query": case.query,
                "expected_document_ids": case.expected_document_ids,
                "retrieved_document_ids": ids,
                "hit": matched,
            }
        )
    return EvaluationReport(
        cases=len(cases),
        hits_at_3=hits,
        recall_at_3=hits / len(cases) if cases else 0.0,
        details=tuple(details),
    )


async def run_hybrid_baseline(
    settings: Settings,
    corpus_root: Path,
    cases: tuple[EvaluationCase, ...] = DEFAULT_CASES,
) -> EvaluationReport:
    """Evaluate the live external-embedding + Pinecone + BM25 path."""

    documents = build_corpus(corpus_root)
    chunks = tuple(
        chunk
        for document in documents
        for chunk in chunk_document(document, ingestion_run_id="evaluation-hybrid")
    )
    retriever = HybridRetriever(
        PineconeKnowledgeIndex(settings),
        OpenAICompatibleEmbeddings(settings),
        lexical_index=CorpusLexicalIndex(chunks),
    )
    details: list[dict[str, object]] = []
    hits = 0
    for case in cases:
        results = await retriever.retrieve(case.query)
        ids = tuple(dict.fromkeys(str(result.metadata["document_id"]) for result in results[:3]))
        matched = bool(set(ids) & set(case.expected_document_ids))
        hits += int(matched)
        details.append(
            {
                "query": case.query,
                "expected_document_ids": case.expected_document_ids,
                "retrieved_document_ids": ids,
                "hit": matched,
            }
        )
    return EvaluationReport(
        cases=len(cases),
        hits_at_3=hits,
        recall_at_3=hits / len(cases) if cases else 0.0,
        details=tuple(details),
    )
