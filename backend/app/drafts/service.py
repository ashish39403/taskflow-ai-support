"""Safe response-draft and operator-reply application services.

Draft generation is grounded in the existing RAG boundary. Reply creation is
deliberately fail-closed and only calls Gmail through the guarded delivery
boundary.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.auth.cognito import AuthenticatedAdmin
from backend.app.config import Settings
from backend.app.db.models import AuditEvent, ResponseDraft, Ticket
from backend.app.email_delivery.workflow import (
    ReplySendResult,
    execute_prepared_reply,
    prepare_reply,
)
from backend.app.rag.grounding import GroundedAnswerService
from backend.app.rag.runtime import search_knowledge


class DraftNotFoundError(LookupError):
    """The requested ticket or draft does not exist."""


class DraftConflictError(ValueError):
    """The requested mutation conflicts with the current resource state."""


class DraftProviderError(RuntimeError):
    """A required retrieval or generation provider is unavailable."""


@dataclass(frozen=True)
class DraftData:
    body_text: str
    source_reference_ids: list[str]
    evidence: list[dict[str, object]]
    warnings: list[str]


async def generate_ticket_draft(
    session: AsyncSession,
    settings: Settings,
    ticket_id: UUID,
    *,
    admin: AuthenticatedAdmin | None = None,
    intent: str | None = None,
    guidance: str | None = None,
) -> ResponseDraft:
    """Generate and persist one grounded draft for the latest inbound message."""

    prompt_ticket_id, subject, body = await _ticket_prompt_inputs(session, ticket_id)
    query = _build_query(subject, body, intent=intent, guidance=guidance)
    try:
        result = await search_knowledge(settings, query, top_k=8)
        grounded = await GroundedAnswerService.from_settings(settings).generate(
            result.context
        )
    except (RuntimeError, ValueError) as exc:
        raise DraftProviderError("Draft providers are not ready") from exc

    warnings: list[str] = []
    if grounded.abstained:
        warnings.append(grounded.reason or "grounded_answer_abstained")
    if result.reranked.used_fallback:
        warnings.append(result.reranked.fallback_reason or "reranker_fallback")
    draft_data = _draft_data(result.context, grounded.answer, grounded.source_references, warnings)

    draft = ResponseDraft(
        ticket_id=prompt_ticket_id,
        created_by_type="AI",
        created_by_admin_id=None,
        body_text=draft_data.body_text,
        source_reference_ids=draft_data.source_reference_ids,
        evidence_json=draft_data.evidence,
        draft_status="draft",
        version=1,
        warnings_json=draft_data.warnings,
        # Migration 0006 predates the ORM server defaults and existing Neon
        # databases may therefore have no database-side timestamp default.
        # Set both values explicitly so draft persistence is portable across
        # old and newly migrated databases.
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    session.add(draft)
    session.add(
        _audit(
            event_type="response_draft_generated",
            ticket_id=prompt_ticket_id,
            actor_type="AI",
            actor_id=None,
            metadata={
                "draft_id": str(draft.id),
                "source_reference_count": len(draft_data.source_reference_ids),
                "abstained": grounded.abstained,
                "warnings": draft_data.warnings,
            },
        )
    )
    await session.commit()
    await session.refresh(draft)
    return draft


async def regenerate_ticket_draft(
    session: AsyncSession,
    settings: Settings,
    draft_id: UUID,
    *,
    admin: AuthenticatedAdmin,
    guidance: str | None = None,
) -> ResponseDraft:
    """Regenerate a draft in place while advancing its optimistic version."""

    draft = await session.get(ResponseDraft, draft_id, with_for_update=True)
    if draft is None:
        raise DraftNotFoundError("Draft not found")
    if draft.draft_status != "draft":
        raise DraftConflictError("Only an active draft can be regenerated")
    ticket_id = draft.ticket_id
    previous_version = int(draft.version)
    await session.rollback()
    replacement = await generate_ticket_draft(
        session,
        settings,
        ticket_id,
        admin=admin,
        guidance=guidance,
    )
    # Keep the generated replacement as a new versioned record. The old draft
    # remains auditable and is explicitly retired so only one active draft is
    # presented for the ticket.
    replacement.version = previous_version + 1
    old = await session.get(ResponseDraft, draft_id, with_for_update=True)
    if old is not None and old.draft_status == "draft":
        old.draft_status = "discarded"
        old.version = previous_version + 1
        await session.commit()
    return replacement


async def update_draft(
    session: AsyncSession,
    draft_id: UUID,
    *,
    admin: AuthenticatedAdmin,
    body_text: str | None = None,
    draft_status: str | None = None,
) -> ResponseDraft:
    """Apply an explicit operator edit or discard action to an active draft."""

    draft = await session.get(ResponseDraft, draft_id, with_for_update=True)
    if draft is None:
        raise DraftNotFoundError("Draft not found")
    if draft.draft_status != "draft":
        raise DraftConflictError("Only an active draft can be edited")
    if body_text is not None:
        draft.body_text = body_text.strip()
    if draft_status is not None:
        draft.draft_status = draft_status
    draft.created_by_type = "Human"
    draft.created_by_admin_id = None
    draft.version += 1
    session.add(
        _audit(
            event_type="response_draft_updated",
            ticket_id=draft.ticket_id,
            actor_type="Human",
            actor_id=admin.subject,
            metadata={"draft_id": str(draft.id), "draft_status": draft.draft_status},
        )
    )
    await session.commit()
    await session.refresh(draft)
    return draft


async def send_reply(
    session: AsyncSession,
    settings: Settings,
    ticket_id: UUID,
    *,
    admin: AuthenticatedAdmin,
    final_body: str,
    draft_id: UUID | None,
    idempotency_key: str,
    expected_version: int | None,
) -> ReplySendResult:
    """Send an explicit operator reply through the guarded Gmail boundary."""

    if not final_body.strip():
        raise DraftConflictError("Reply body cannot be empty")
    prepared = await prepare_reply(
        session,
        ticket_id=ticket_id,
        body_text=final_body,
        draft_id=draft_id,
        idempotency_key=idempotency_key,
        expected_version=expected_version,
        sender_address=settings.gmail_support_email or "",
        automation_mode=settings.automation_mode,
        automatic=False,
        sender_type="Human",
    )
    if isinstance(prepared, ReplySendResult):
        return prepared
    result = await execute_prepared_reply(session, settings, prepared)
    if result.status == "sent":
        session.add(
            _audit(
                event_type="operator_reply_confirmed",
                ticket_id=ticket_id,
                actor_type="Human",
                actor_id=admin.subject,
                metadata={"delivery_attempt_id": result.delivery_attempt_id},
            )
        )
        await session.commit()
    return result


async def get_draft(session: AsyncSession, draft_id: UUID) -> ResponseDraft:
    draft = await session.get(ResponseDraft, draft_id)
    if draft is None:
        raise DraftNotFoundError("Draft not found")
    return draft


async def _ticket_prompt_inputs(
    session: AsyncSession, ticket_id: UUID
) -> tuple[UUID, str | None, str]:
    ticket = await session.scalar(
        select(Ticket)
        .where(Ticket.id == ticket_id)
        .options(selectinload(Ticket.messages))
    )
    if ticket is None:
        raise DraftNotFoundError("Ticket not found")
    if ticket.state == "resolved":
        raise DraftConflictError("Resolved tickets cannot receive a new draft")
    inbound = [message for message in ticket.messages if message.direction == "inbound"]
    if not inbound:
        raise DraftConflictError("Ticket has no inbound customer message")
    latest = max(inbound, key=lambda message: message.created_at)
    # Capture ORM attributes before rollback. SQLAlchemy expires loaded
    # attributes on rollback; reading them afterwards would trigger an
    # implicit async refresh outside greenlet_spawn and fail with
    # MissingGreenlet.
    subject = latest.subject
    body_text = latest.body_text
    await session.rollback()
    return ticket_id, subject, body_text


def _build_query(
    subject: str | None,
    body: str,
    *,
    intent: str | None,
    guidance: str | None,
) -> str:
    parts = [f"Customer subject: {subject or '(No subject)'}", f"Customer message: {body}"]
    if intent:
        parts.append(f"Operator intent: {intent}")
    if guidance:
        parts.append(f"Operator guidance: {guidance}")
    return "\n".join(parts)[:12000]


def _draft_data(context, answer: str, source_ids: tuple[str, ...], warnings: list[str]) -> DraftData:
    allowed = set(source_ids)
    evidence: list[dict[str, object]] = []
    for reference, candidate in zip(context.source_references, context.evidence, strict=True):
        if reference.chunk_id not in allowed:
            continue
        evidence.append(
            {
                "source_document_id": reference.source_id,
                "document_title": candidate.metadata.get("document_title"),
                "section": reference.section,
                "chunk_id": reference.chunk_id,
                "document_version": reference.document_version,
                "retrieval_method": "hybrid_rrf",
                "retrieval_score": candidate.fused_score,
                "rerank_score": candidate.rerank_score,
                "rank": reference.rank,
                "snippet": candidate.text[:600],
            }
        )
    return DraftData(answer, list(source_ids), evidence, warnings)


def _audit(*, event_type: str, ticket_id: UUID, actor_type: str, actor_id: str | None, metadata: dict[str, object]) -> AuditEvent:
    return AuditEvent(
        event_type=event_type,
        actor_type=actor_type,
        actor_id=actor_id,
        entity_type="ticket",
        entity_id=ticket_id,
        correlation_id=str(uuid4()),
        metadata_json=metadata,
        created_at=datetime.now(UTC),
    )
