"""Deterministic Markdown discovery, cleaning, and structure-aware chunking."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from .models import ChunkRecord, SourceDocument, utc_now

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_WORD_RE = re.compile(r"\S+")


class CorpusValidationError(ValueError):
    """Raised when the approved corpus cannot be indexed safely."""


@dataclass(frozen=True)
class ManifestEntry:
    document_id: str
    filename: str
    title: str
    version: str
    visibility: str
    effective_date: str | None


def clean_markdown(text: str) -> str:
    """Normalize presentation whitespace without changing policy meaning."""

    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.split("\n")]
    cleaned: list[str] = []
    blank_pending = False
    for line in lines:
        if line.strip():
            if blank_pending and cleaned:
                cleaned.append("")
            cleaned.append(line.strip())
            blank_pending = False
        else:
            blank_pending = True
    return "\n".join(cleaned).strip()


def _checksum(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _load_manifest(manifest_path: Path) -> tuple[ManifestEntry, ...]:
    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CorpusValidationError("manifest.json is unreadable or invalid") from exc
    if not isinstance(raw, list) or not raw:
        raise CorpusValidationError("manifest must contain at least one document")
    entries: list[ManifestEntry] = []
    for item in raw:
        if not isinstance(item, dict):
            raise CorpusValidationError("manifest entries must be objects")
        try:
            entries.append(
                ManifestEntry(
                    document_id=str(item["document_id"]),
                    filename=str(item["filename"]),
                    title=str(item["title"]),
                    version=str(item["version"]),
                    visibility=str(item["visibility"]),
                    effective_date=(
                        str(item["effective_date"])
                        if item.get("effective_date") is not None
                        else None
                    ),
                )
            )
        except (KeyError, TypeError) as exc:
            raise CorpusValidationError("manifest entry is missing required fields") from exc
    return tuple(sorted(entries, key=lambda entry: entry.document_id))


def _parse_sections(text: str, title: str) -> tuple[tuple[str, int, str], ...]:
    headings: list[tuple[str, int, int]] = []
    for index, line in enumerate(text.splitlines()):
        match = _HEADING_RE.match(line)
        if match:
            headings.append((match.group(2), len(match.group(1)), index))
    if not headings:
        return ((title, 1, text),)

    sections: list[tuple[str, int, str]] = []
    path: list[tuple[int, str]] = []
    for position, (heading, level, start) in enumerate(headings):
        end = headings[position + 1][2] if position + 1 < len(headings) else len(text.splitlines())
        while path and path[-1][0] >= level:
            path.pop()
        path.append((level, heading))
        heading_path = " > ".join(item[1] for item in path)
        body = "\n".join(text.splitlines()[start + 1 : end]).strip()
        if body:
            sections.append((heading_path, level, body))
    return tuple(sections)


def _safe_source(root: Path, relative: str) -> Path:
    candidate = (root / relative).resolve()
    root_resolved = root.resolve()
    if root_resolved not in candidate.parents:
        raise CorpusValidationError(f"manifest path escapes corpus root: {relative}")
    if candidate.is_symlink() or candidate.suffix.lower() != ".md":
        raise CorpusValidationError(f"unsupported or linked source: {relative}")
    return candidate


def build_corpus(corpus_root: Path, *, ingestion_run_id: str | None = None) -> tuple[SourceDocument, ...]:
    """Load the strict manifest and produce deterministic source documents."""

    root = corpus_root.resolve()
    entries = _load_manifest(root / "manifest.json")
    run_id = ingestion_run_id or str(uuid4())
    del run_id  # The run ID belongs to chunks; documents remain content-derived.
    documents: list[SourceDocument] = []
    for entry in entries:
        path = _safe_source(root, entry.filename)
        try:
            normalized = clean_markdown(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError) as exc:
            raise CorpusValidationError(f"unable to read {entry.filename}") from exc
        if not normalized:
            raise CorpusValidationError(f"empty document: {entry.filename}")
        sections = _parse_sections(normalized, entry.title)
        if not sections:
            raise CorpusValidationError(f"document has no content sections: {entry.filename}")
        checksum = _checksum(normalized)
        document_version = _checksum(
            json.dumps(
                {
                    "document_id": entry.document_id,
                    "version": entry.version,
                    "checksum": checksum,
                    "effective_date": entry.effective_date,
                },
                sort_keys=True,
            )
        )[:16]
        documents.append(
            SourceDocument(
                document_id=entry.document_id,
                title=entry.title,
                source_file=entry.filename,
                version=entry.version,
                effective_date=entry.effective_date,
                visibility=(
                    "internal_policy" if entry.visibility == "internal" else "public_guidance"
                ),
                normalized_text=normalized,
                content_checksum=checksum,
                document_version=document_version,
                sections=sections,
            )
        )
    return tuple(documents)


def _split_words(text: str, max_words: int, overlap: int) -> list[str]:
    words = _WORD_RE.findall(text)
    if len(words) <= max_words:
        return [text.strip()]
    pieces: list[str] = []
    start = 0
    while start < len(words):
        end = min(len(words), start + max_words)
        pieces.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = max(start + 1, end - overlap)
    return pieces


def chunk_document(
    document: SourceDocument,
    *,
    ingestion_run_id: str,
    embedding_profile: str = "unconfigured",
    target_words: int = 500,
    max_words: int = 700,
    overlap_words: int = 75,
) -> tuple[ChunkRecord, ...]:
    """Chunk by headings first, then split oversized sections deterministically."""

    if not ingestion_run_id.strip():
        raise ValueError("ingestion_run_id is required")
    if not 1 <= target_words <= max_words:
        raise ValueError("target_words must be between one and max_words")
    chunks: list[ChunkRecord] = []
    for heading, level, body in document.sections:
        prefix = f"{document.title}\n{heading}\n"
        section_text = prefix + body
        pieces = _split_words(section_text, max_words, overlap_words)
        for piece in pieces:
            content_checksum = _checksum(piece)
            position = len(chunks)
            stable_input = "|".join(
                [
                    document.document_id,
                    document.document_version,
                    heading,
                    str(position),
                    content_checksum,
                ]
            )
            chunk_id = f"{document.document_id.lower()}-{_checksum(stable_input)[:20]}"
            chunks.append(
                ChunkRecord(
                    document_id=document.document_id,
                    chunk_id=chunk_id,
                    source_file=document.source_file,
                    document_title=document.title,
                    section_heading=heading,
                    heading_level=level,
                    chunk_position=position,
                    document_version=document.document_version,
                    content_checksum=content_checksum,
                    visibility=document.visibility,
                    body=piece,
                    ingestion_run_id=ingestion_run_id,
                    ingested_at=utc_now(),
                    embedding_profile=embedding_profile,
                )
            )
    return tuple(chunks)
