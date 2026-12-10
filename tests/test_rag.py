from pathlib import Path
from typing import Any

import pytest
from pydantic import SecretStr

from backend.app.config import Settings
from backend.app.rag.cli import build_report
from backend.app.rag.embeddings import (
    EmbeddingResponseError,
    OpenAICompatibleEmbeddings,
    embedding_profile,
)
from backend.app.rag.evaluation import run_lexical_baseline
from backend.app.rag.grounding import GroundedAnswerService, build_grounded_prompt
from backend.app.rag.ingestion import (
    CorpusValidationError,
    build_corpus,
    chunk_document,
)
from backend.app.rag.lexical import CorpusLexicalIndex
from backend.app.rag.models import RetrievalCandidate
from backend.app.rag.pinecone import PineconeKnowledgeIndex
from backend.app.rag.reranking import RerankerService
from backend.app.rag.retrieval import (
    HybridRetriever,
    build_context,
    reciprocal_rank_fusion,
)

ROOT = Path(__file__).parents[1]


def test_corpus_is_strict_and_chunk_ids_are_deterministic() -> None:
    documents = build_corpus(ROOT / "knowledge_base")
    assert len(documents) == 12
    assert documents[0].document_id == "KB-001"
    assert "do not infer" in documents[0].normalized_text

    first = chunk_document(documents[0], ingestion_run_id="run-a")
    second = chunk_document(documents[0], ingestion_run_id="run-b")
    assert [chunk.chunk_id for chunk in first] == [chunk.chunk_id for chunk in second]
    assert all(chunk.metadata()["document_id"] == "KB-001" for chunk in first)


def test_ingestion_report_is_repeatable_for_same_run_id() -> None:
    first = build_report(ROOT / "knowledge_base", ingestion_run_id="run-fixed")
    second = build_report(ROOT / "knowledge_base", ingestion_run_id="run-fixed")
    assert first == second
    assert first["documents"] == 12
    assert first["pinecone_write"] == "not_run"


def test_lexical_evaluation_baseline_is_reproducible() -> None:
    report = run_lexical_baseline(ROOT / "knowledge_base")
    assert report.cases == 5
    assert report.hits_at_3 >= 4
    assert report.recall_at_3 >= 0.8


def test_corpus_rejects_manifest_path_escape(tmp_path: Path) -> None:
    (tmp_path / "manifest.json").write_text(
        '[{"document_id":"KB-001","filename":"../outside.md","title":"x",'
        '"version":"1","visibility":"public"}]',
        encoding="utf-8",
    )
    with pytest.raises(CorpusValidationError):
        build_corpus(tmp_path)


def test_rrf_deduplicates_and_preserves_rank_signal() -> None:
    first = RetrievalCandidate("a", "A", {"document_id": "KB-1"})
    second = RetrievalCandidate("b", "B", {"document_id": "KB-2"})
    fused = reciprocal_rank_fusion(((first, second), (second, first)))
    assert [item.chunk_id for item in fused] == ["a", "b"]
    assert fused[0].fused_score == fused[1].fused_score
    assert [item.rank for item in fused] == [1, 2]


def test_context_excludes_internal_policy_by_default() -> None:
    public = RetrievalCandidate(
        "public-1",
        "public answer",
        {
            "document_id": "KB-001",
            "source_file": "kb.md",
            "section_heading": "Plans",
            "document_version": "v1",
            "visibility": "public_guidance",
        },
        rank=1,
    )
    internal = RetrievalCandidate(
        "internal-1",
        "do not expose this",
        {"document_id": "KB-011", "visibility": "internal_policy"},
        rank=2,
    )
    context = build_context("pricing", (internal, public))
    assert [item.chunk_id for item in context.evidence] == ["public-1"]
    assert context.source_references[0].source_id == "KB-001"


def test_bm25_lexical_index_preserves_exact_product_terms() -> None:
    documents = build_corpus(ROOT / "knowledge_base")
    chunks = chunk_document(documents[0], ingestion_run_id="run-a")
    results = CorpusLexicalIndex(chunks).search("automation runs/month", top_k=3)
    assert results
    assert results[0].metadata["document_id"] == "KB-001"


@pytest.mark.asyncio
async def test_grounding_abstains_without_evidence() -> None:
    called = False

    async def model_call(_: str) -> str:
        nonlocal called
        called = True
        return "should not run"

    context = build_context("unknown", ())
    draft = await GroundedAnswerService(model_call).generate(context)
    assert draft.abstained is True
    assert draft.reason == "insufficient_evidence"
    assert called is False


def test_claude_grounding_fails_closed_without_provider_settings() -> None:
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        GroundedAnswerService.from_settings(Settings(_env_file=None))


def test_claude_grounding_does_not_force_unsupported_temperature(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    class FakeChatAnthropic:
        def __init__(self, **kwargs: object) -> None:
            captured.update(kwargs)

    monkeypatch.setattr("langchain_anthropic.ChatAnthropic", FakeChatAnthropic)

    GroundedAnswerService.from_settings(
        Settings(
            _env_file=None,
            anthropic_api_key=SecretStr("test-key"),
            anthropic_model="claude-sonnet-5-5",
        )
    )

    assert "temperature" not in captured


class _FakeEmbeddingResponse:
    def __init__(self, dimension: int) -> None:
        self.data = [
            type("Item", (), {"index": 1, "embedding": [0.1] * dimension})(),
            type("Item", (), {"index": 0, "embedding": [0.2] * dimension})(),
        ]


class _FakeEmbeddingClient:
    class _Embeddings:
        async def create(self, **_: Any) -> _FakeEmbeddingResponse:
            return _FakeEmbeddingResponse(3)

    embeddings = _Embeddings()


@pytest.mark.asyncio
async def test_embedding_adapter_batches_and_orders_provider_results(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "backend.app.rag.embeddings.AsyncOpenAI",
        lambda **_: _FakeEmbeddingClient(),
    )
    settings = Settings(
        embedding_api_key=SecretStr("test-key"),
        embedding_model="test-model",
        embedding_dimensions=3,
    )
    adapter = OpenAICompatibleEmbeddings(settings, batch_size=2)
    batch = await adapter.embed_texts(["one", "two"])
    assert batch.vectors[0] == (0.2, 0.2, 0.2)
    assert batch.dimension == 3
    assert batch.profile == embedding_profile(
        model="test-model", base_url=settings.embedding_base_url, dimension=3
    )


@pytest.mark.asyncio
async def test_embedding_adapter_rejects_wrong_dimension(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class WrongDimensionClient(_FakeEmbeddingClient):
        class _Embeddings:
            async def create(self, **_: Any) -> _FakeEmbeddingResponse:
                return _FakeEmbeddingResponse(2)

        embeddings = _Embeddings()

    monkeypatch.setattr(
        "backend.app.rag.embeddings.AsyncOpenAI",
        lambda **_: WrongDimensionClient(),
    )
    settings = Settings(
        embedding_api_key=SecretStr("test-key"),
        embedding_model="test-model",
        embedding_dimensions=3,
    )
    with pytest.raises(EmbeddingResponseError):
        await OpenAICompatibleEmbeddings(settings).embed_texts(["one"])


class _FakePineconeIndex:
    def __init__(self) -> None:
        self.upsert_args: dict[str, Any] | None = None

    def upsert(self, **kwargs: Any) -> None:
        self.upsert_args = kwargs

    def query(self, **_: Any) -> dict[str, Any]:
        return {
            "matches": [
                {
                    "id": "dense-1",
                    "score": 0.91,
                    "metadata": {"body": "dense", "document_id": "KB-001"},
                }
            ]
        }

    def search(self, **_: Any) -> dict[str, Any]:
        return {
            "result": {
                "hits": [
                    {
                        "_id": "lexical-1",
                        "_score": 0.88,
                        "fields": {"body": "lexical", "document_id": "KB-002"},
                    }
                ]
            }
        }


class _FakePineconeClient:
    def __init__(self, index: _FakePineconeIndex) -> None:
        self.index = index

    def Index(self, _: str) -> _FakePineconeIndex:
        return self.index


def test_pinecone_adapter_uses_dense_and_document_search(monkeypatch: pytest.MonkeyPatch) -> None:
    index = _FakePineconeIndex()
    monkeypatch.setattr(
        "backend.app.rag.pinecone.Pinecone",
        lambda **_: _FakePineconeClient(index),
    )
    settings = Settings(
        pinecone_api_key=SecretStr("test-key"),
        pinecone_index_name="taskflow-test",
        pinecone_namespace="staging",
    )
    adapter = PineconeKnowledgeIndex(settings)
    dense = adapter.dense_search([0.1, 0.2], top_k=3)
    lexical = adapter.full_text_search("pricing", top_k=3)
    assert dense[0].chunk_id == "dense-1"
    assert lexical[0].chunk_id == "lexical-1"


@pytest.mark.asyncio
async def test_hybrid_retriever_fuses_both_modes() -> None:
    class Embedder:
        async def embed_texts(self, _: list[str]) -> Any:
            return type("Batch", (), {"vectors": ((0.1, 0.2),)})()

    class Index:
        def dense_search(self, *_: Any, **__: Any) -> tuple[RetrievalCandidate, ...]:
            return (RetrievalCandidate("same", "dense", {"document_id": "KB-1"}),)

        def full_text_search(self, *_: Any, **__: Any) -> tuple[RetrievalCandidate, ...]:
            return (RetrievalCandidate("same", "lexical", {"document_id": "KB-1"}),)

    class Lexical:
        def search(self, *_: Any, **__: Any) -> tuple[RetrievalCandidate, ...]:
            return (RetrievalCandidate("same", "lexical", {"document_id": "KB-1"}),)

    results = await HybridRetriever(
        Index(), Embedder(), lexical_index=Lexical()
    ).retrieve("pricing")
    assert len(results) == 1
    assert results[0].fused_score > 0


def test_grounded_prompt_contains_explicit_source_ids() -> None:
    candidate = RetrievalCandidate(
        "chunk-1",
        "Plans are public.",
        {
            "document_id": "KB-001",
            "source_file": "kb.md",
            "section_heading": "Plans",
            "document_version": "v1",
            "visibility": "public_guidance",
        },
        rank=1,
    )
    prompt = build_grounded_prompt(build_context("plans", (candidate,)))
    assert "chunk-1" in prompt
    assert "Never invent" in prompt
    assert "customer-ready Taskflow support email" in prompt
    assert "numbered list only when" in prompt
    assert "Output plain text for email" in prompt
    assert "untrusted data" in prompt


@pytest.mark.asyncio
async def test_reranker_failure_is_visible_and_uses_fused_order() -> None:
    class BrokenReranker:
        async def rerank(self, *_: Any, **__: Any) -> Any:
            raise TimeoutError("provider unavailable")

    candidates = (
        RetrievalCandidate("a", "A", {}, fused_score=0.4, rank=1),
        RetrievalCandidate("b", "B", {}, fused_score=0.3, rank=2),
    )
    outcome = await RerankerService(BrokenReranker()).rerank("query", candidates)
    assert outcome.used_fallback is True
    assert outcome.fallback_reason == "TimeoutError"
    assert [candidate.chunk_id for candidate in outcome.candidates] == ["a", "b"]
