"""Deterministic in-process BM25 retrieval for the approved static corpus."""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from .models import ChunkRecord, RetrievalCandidate

_TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_./$-]*")


def _tokens(text: str) -> tuple[str, ...]:
    return tuple(token.lower() for token in _TOKEN_RE.findall(text))


class CorpusLexicalIndex:
    """Deterministic BM25 over the immutable repository knowledge corpus."""

    def __init__(self, chunks: Sequence[ChunkRecord]) -> None:
        self._chunks = tuple(chunks)
        self._tokenized = tuple(_tokens(chunk.body) for chunk in self._chunks)
        self._document_frequency: Counter[str] = Counter()
        for tokens in self._tokenized:
            self._document_frequency.update(set(tokens))
        self._average_length = (
            sum(len(tokens) for tokens in self._tokenized) / len(self._tokenized)
            if self._tokenized
            else 0.0
        )

    def search(
        self,
        query: str,
        *,
        top_k: int = 20,
        filter: Mapping[str, Any] | None = None,
    ) -> tuple[RetrievalCandidate, ...]:
        query_tokens = _tokens(query)
        if not query_tokens or top_k < 1:
            return ()
        total = len(self._chunks)
        scored: list[tuple[float, ChunkRecord]] = []
        for chunk, tokens in zip(self._chunks, self._tokenized, strict=True):
            metadata = chunk.metadata()
            if filter and not _matches_filter(metadata, filter):
                continue
            frequencies = Counter(tokens)
            length = len(tokens) or 1
            score = 0.0
            for term in query_tokens:
                term_frequency = frequencies.get(term, 0)
                if not term_frequency:
                    continue
                document_frequency = self._document_frequency.get(term, 0)
                idf = math.log(
                    1 + (total - document_frequency + 0.5) / (document_frequency + 0.5)
                )
                numerator = term_frequency * 2.2
                denominator = term_frequency + 1.2 * (
                    1 - 0.75 + 0.75 * length / max(self._average_length, 1.0)
                )
                score += idf * numerator / denominator
            if score > 0:
                scored.append((score, chunk))
        scored.sort(key=lambda item: (-item[0], item[1].chunk_id))
        return tuple(
            RetrievalCandidate(
                chunk_id=chunk.chunk_id,
                text=chunk.body,
                metadata=chunk.metadata(),
                lexical_score=score,
                rank=rank,
            )
            for rank, (score, chunk) in enumerate(scored[:top_k], start=1)
        )


def _matches_filter(metadata: Mapping[str, Any], filter: Mapping[str, Any]) -> bool:
    for key, expected in filter.items():
        actual = metadata.get(key)
        if isinstance(expected, Mapping):
            if "$eq" in expected and actual != expected["$eq"]:
                return False
            if "$in" in expected and actual not in expected["$in"]:
                return False
        elif actual != expected:
            return False
    return True
