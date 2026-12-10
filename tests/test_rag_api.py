from types import SimpleNamespace

from fastapi.testclient import TestClient

from backend.app.api import routes
from backend.app.auth.cognito import require_admin
from backend.app.main import app
from backend.app.rag.models import ContextEnvelope, RetrievalCandidate, SourceReference
from backend.app.rag.query import QueryPlan
from backend.app.rag.reranking import RerankOutcome
from backend.app.rag.runtime import RagSearchResult


def test_rag_search_is_protected() -> None:
    response = TestClient(app).post("/api/v1/rag/search", json={"query": "pricing"})
    assert response.status_code == 401


def test_rag_search_returns_sources_and_fallback_status(monkeypatch) -> None:
    candidate = RetrievalCandidate(
        "chunk-1",
        "Pro costs $12 per member per month.",
        {
            "document_id": "KB-001",
            "section_heading": "Plans",
            "document_version": "version-1",
            "visibility": "public_guidance",
        },
        fused_score=0.2,
        rank=1,
    )
    reference = SourceReference(
        source_id="KB-001",
        chunk_id="chunk-1",
        source_file="kb-001.md",
        section="Plans",
        document_version="version-1",
        rank=1,
    )
    result = RagSearchResult(
        plan=QueryPlan("pricing", "pricing", False),
        retrieved=(candidate,),
        reranked=RerankOutcome(
            (candidate,), used_fallback=True, fallback_reason="reranker_not_configured"
        ),
        context=ContextEnvelope("pricing", (candidate,), (reference,)),
    )

    async def fake_admin() -> object:
        return SimpleNamespace(subject="admin")

    async def fake_search(*_: object, **__: object) -> RagSearchResult:
        return result

    monkeypatch.setattr(routes, "search_knowledge", fake_search)
    app.dependency_overrides[require_admin] = fake_admin
    try:
        response = TestClient(app).post(
            "/api/v1/rag/search",
            json={"query": "pricing", "top_k": 3},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["normalized_query"] == "pricing"
    assert body["candidates"][0]["source_id"] == "KB-001"
    assert body["sources"][0]["chunk_id"] == "chunk-1"
    assert body["reranker_fallback"] is True
