"""Repeatable local corpus inspection and ingestion manifest report."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from uuid import uuid4

from backend.app.config import get_settings

from .evaluation import run_hybrid_baseline, run_lexical_baseline
from .ingestion import build_corpus, chunk_document
from .service import ingest_corpus_to_pinecone


def build_report(corpus_root: Path, *, ingestion_run_id: str | None = None) -> dict[str, object]:
    run_id = ingestion_run_id or str(uuid4())
    documents = build_corpus(corpus_root, ingestion_run_id=run_id)
    chunks = [
        chunk
        for document in documents
        for chunk in chunk_document(document, ingestion_run_id=run_id)
    ]
    return {
        "run_id": run_id,
        "source_root": str(corpus_root),
        "documents": len(documents),
        "chunks": len(chunks),
        "document_ids": [document.document_id for document in documents],
        "content_checksums": {
            document.document_id: document.content_checksum for document in documents
        },
        "chunk_ids": [chunk.chunk_id for chunk in chunks],
        "pinecone_write": "not_run",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect Taskflow RAG corpus")
    parser.add_argument("--corpus-root", type=Path, default=Path("knowledge_base"))
    parser.add_argument("--run-id")
    parser.add_argument(
        "--write",
        action="store_true",
        help="embed and upsert into the configured namespace after validation",
    )
    parser.add_argument("--namespace")
    parser.add_argument("--evaluate", action="store_true")
    parser.add_argument("--hybrid-evaluate", action="store_true")
    args = parser.parse_args()
    if args.hybrid_evaluate:
        report = asyncio.run(
            run_hybrid_baseline(get_settings(), args.corpus_root)
        )
        output = {
            "mode": "hybrid_live",
            "cases": report.cases,
            "hits_at_3": report.hits_at_3,
            "recall_at_3": report.recall_at_3,
            "details": report.details,
        }
    elif args.evaluate:
        report = run_lexical_baseline(args.corpus_root)
        output = {
            "cases": report.cases,
            "hits_at_3": report.hits_at_3,
            "recall_at_3": report.recall_at_3,
            "details": report.details,
        }
    elif not args.write:
        output = build_report(args.corpus_root, ingestion_run_id=args.run_id)
    else:
        result = asyncio.run(
            ingest_corpus_to_pinecone(
                get_settings(),
                args.corpus_root,
                namespace=args.namespace,
                ingestion_run_id=args.run_id,
            )
        )
        output = {
            "run_id": result.run_id,
            "namespace": result.namespace,
            "documents": result.document_count,
            "chunks": result.chunk_count,
            "embedding_dimension": result.embedding_dimension,
            "validation_hit_count": result.validation_hit_count,
            "active_namespace_changed": False,
        }
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
