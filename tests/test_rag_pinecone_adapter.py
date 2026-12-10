from types import SimpleNamespace

from backend.app.rag.pinecone import PineconeKnowledgeIndex


class EmptyIndex:
    def query(self, **_kwargs):
        return SimpleNamespace(matches=[])

    def search(self, **_kwargs):
        return SimpleNamespace(result=SimpleNamespace(hits=[]))


def test_empty_pinecone_sdk_responses_are_safe() -> None:
    index = object.__new__(PineconeKnowledgeIndex)
    index._index = EmptyIndex()
    index.namespace = "taskflow-kb-v1"

    assert index.dense_search([0.1, 0.2]) == ()
    assert index.full_text_search("unmatched question") == ()
