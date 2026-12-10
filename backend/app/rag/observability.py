"""Optional Langfuse telemetry with query/content redaction by default."""

from __future__ import annotations

import hashlib
from typing import Any

from backend.app.config import Settings

from .runtime_types import SearchTelemetry


class RagTraceRecorder:
    def __init__(self, settings: Settings) -> None:
        self._client: Any | None = None
        if settings.langfuse_public_key and settings.langfuse_secret_key:
            from langfuse import Langfuse

            self._client = Langfuse(
                public_key=settings.langfuse_public_key,
                secret_key=settings.langfuse_secret_key.get_secret_value(),
                host=settings.langfuse_base_url,
            )

    def record_search(self, telemetry: SearchTelemetry) -> None:
        if self._client is None:
            return
        try:
            trace = self._client.trace(
                name="taskflow.rag.search",
                input={
                    "query_sha256": hashlib.sha256(
                        telemetry.query.encode("utf-8")
                    ).hexdigest(),
                    "query_length": len(telemetry.query),
                },
                metadata={
                    "retrieved_count": telemetry.retrieved_count,
                    "selected_count": telemetry.selected_count,
                    "reranker_fallback": telemetry.reranker_fallback,
                },
            )
            trace.update(
                output={
                    "source_ids": list(telemetry.source_ids),
                    "insufficient_evidence": telemetry.insufficient_evidence,
                }
            )
            self._client.flush()
        except Exception:  # noqa: BLE001
            # Observability must never make retrieval unavailable.
            return
