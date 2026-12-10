"""Conservative query normalization for exact-term support retrieval."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class QueryPlan:
    original: str
    normalized: str
    rewrite_required: bool
    rewrite_reason: str | None = None


def build_query_plan(query: str) -> QueryPlan:
    original = query.strip()
    if not original:
        raise ValueError("query cannot be empty")
    lines = [line.strip() for line in original.replace("\r\n", "\n").splitlines()]
    meaningful = [line for line in lines if line and not line.startswith(">")]
    normalized = re.sub(r"\s+", " ", " ".join(meaningful)).strip()
    follow_up = bool(
        re.search(r"\b(that|it|still|again|same|there)\b", normalized, re.IGNORECASE)
    ) and len(normalized.split()) <= 12
    return QueryPlan(
        original=original,
        normalized=normalized or original,
        rewrite_required=follow_up,
        rewrite_reason="short_follow_up_requires_conversation_context" if follow_up else None,
    )
