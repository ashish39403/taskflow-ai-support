"""Prepared reply workflow shared by automatic and operator sends."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from backend.app.config import Settings
from backend.app.db.models import (
    AuditEvent,
    AutomationSetting,
    EmailDeliveryAttempt,
    EmailMessage,
    ResponseDraft,
    Ticket,
)
from backend.app.gmail.client import GmailConfigurationError, build_gmail_service

from .service import DeliveryAttemptResult, deliver_with_gmail


@dataclass(frozen=True)
class ReplySendResult:
    status: str
    detail: str
    message_id: str | None = None
    delivery_attempt_id: str | None = None


@dataclass(frozen=True)
class PreparedReply:
    ticket_id: UUID
    draft_id: UUID | None
    attempt_id: UUID
    expected_ticket_version: int
    sender_address: str
    recipient_address: str
    subject: str
    body_text: str
    gmail_thread_id: str
    in_reply_to: str | None
    automatic: bool
    automation_mode: str


async def prepare_reply(
    session: AsyncSession,
    *,
    ticket_id: UUID,
    body_text: str,
    draft_id: UUID | None,
    idempotency_key: str,
    expected_version: int | None,
    sender_address: str,
    automation_mode: str,
    automatic: bool,
    sender_type: str = "Human",
) -> PreparedReply | ReplySendResult:
    """Run the final policy gate and create one durable pending attempt."""

    async with session.begin():
        ticket = await session.scalar(
            select(Ticket)
            .where(Ticket.id == ticket_id)
            .options(selectinload(Ticket.customer), selectinload(Ticket.messages))
            .with_for_update()
        )
        if ticket is None:
            return ReplySendResult("failed", "Ticket not found")
        if ticket.state == "resolved":
            return ReplySendResult("suppressed", "Resolved tickets cannot receive a reply")
        if expected_version is not None and ticket.version != expected_version:
            return ReplySendResult("suppressed", "Ticket changed; refresh before sending")
        if automatic:
            if automation_mode.lower() != "live":
                return ReplySendResult("suppressed", "Automation mode does not permit automatic delivery")
            if ticket.ownership_status != "ai" or ticket.state in {"human_handling", "escalated"}:
                return ReplySendResult("suppressed", "Human-owned or escalated tickets cannot receive automatic replies")

        draft = None
        if draft_id is not None:
            draft = await session.get(ResponseDraft, draft_id, with_for_update=True)
            if draft is None or draft.ticket_id != ticket_id:
                return ReplySendResult("failed", "Draft not found for ticket")
            if draft.draft_status != "draft":
                return ReplySendResult("suppressed", "Only an active draft can be sent")
            if automatic and (
                not draft.source_reference_ids
                or any(
                    warning in {"insufficient_evidence", "empty_model_response"}
                    for warning in (draft.warnings_json or [])
                )
            ):
                return ReplySendResult("suppressed", "Draft did not pass the evidence gate")
            if not body_text.strip():
                body_text = draft.body_text

        existing = await session.scalar(
            select(EmailDeliveryAttempt).where(
                EmailDeliveryAttempt.idempotency_key == idempotency_key
            )
        )
        if existing is not None:
            return ReplySendResult(
                _attempt_api_status(existing.status),
                "An attempt already exists for this idempotency key",
                provider_message_id(existing),
                str(existing.id),
            )

        inbound = [message for message in ticket.messages if message.direction == "inbound"]
        latest = max(inbound, key=lambda message: message.created_at) if inbound else None
        subject = (latest.subject if latest else None) or "Taskflow Support"
        subject = subject if subject.casefold().startswith("re:") else f"Re: {subject}"
        outbound = EmailMessage(
            ticket_id=ticket.id,
            gmail_message_id=None,
            gmail_thread_id=ticket.gmail_thread_id,
            direction="outbound",
            sender_address=sender_address,
            subject=subject,
            body_text=body_text.strip(),
            has_attachments=False,
        )
        session.add(outbound)
        await session.flush()
        attempt = EmailDeliveryAttempt(
            ticket_id=ticket.id,
            email_message_id=outbound.id,
            idempotency_key=idempotency_key,
            recipient_address=ticket.customer.email_address,
            delivery_mode=automation_mode.lower().replace(" ", "_"),
            sender_type=sender_type,
            status="pending",
            attempt_count=0,
        )
        session.add(attempt)
        await session.flush()
        return PreparedReply(
            ticket_id=ticket.id,
            draft_id=draft.id if draft is not None else None,
            attempt_id=attempt.id,
            expected_ticket_version=ticket.version,
            sender_address=sender_address,
            recipient_address=ticket.customer.email_address,
            subject=subject,
            body_text=body_text.strip(),
            gmail_thread_id=ticket.gmail_thread_id,
            in_reply_to=latest.gmail_message_id if latest else None,
            automatic=automatic,
            automation_mode=automation_mode,
        )


async def execute_prepared_reply(
    session: AsyncSession,
    settings: Settings,
    prepared: PreparedReply,
) -> ReplySendResult:
    """Execute the provider call and finalize durable local state."""

    if prepared.automatic:
        current_mode = await _current_automation_mode(session, settings)
        if current_mode.lower() != "live":
            result = await _record_provider_failure(
                session,
                prepared.attempt_id,
                "AUTOMATION_MODE_CHANGED",
                "Automation mode changed before the provider call.",
            )
            if result is not None:
                await _audit_delivery(
                    session, prepared, "suppressed", result.provider_message_id
                )
            return ReplySendResult(
                "suppressed", "Automation mode changed before delivery"
            )

    try:
        gmail_service = build_gmail_service(settings)
    except (GmailConfigurationError, ImportError) as exc:
        result = await _record_provider_failure(
            session, prepared.attempt_id, "GMAIL_NOT_CONFIGURED", str(exc)
        )
        return _reply_result(result, "Gmail delivery is not configured")

    result = await deliver_with_gmail(
        session,
        gmail_service,
        prepared.attempt_id,
        sender_address=prepared.sender_address,
        recipient_address=prepared.recipient_address,
        subject=prepared.subject,
        body_text=prepared.body_text,
        gmail_thread_id=prepared.gmail_thread_id,
        in_reply_to=prepared.in_reply_to,
    )
    if result is None:
        return ReplySendResult("failed", "Delivery attempt disappeared")
    if result.status != "sent":
        await _audit_delivery(session, prepared, result.status, result.provider_message_id)
        return _reply_result(result, "Gmail did not confirm delivery")

    async with session.begin():
        ticket = await session.get(Ticket, prepared.ticket_id, with_for_update=True)
        draft = (
            await session.get(ResponseDraft, prepared.draft_id, with_for_update=True)
            if prepared.draft_id
            else None
        )
        if draft is not None:
            draft.draft_status = "sent"
            draft.version += 1
        if ticket is not None:
            if ticket.version == prepared.expected_ticket_version:
                ticket.state = "awaiting_customer"
                ticket.resolution_type = None
                ticket.version += 1
            session.add(
                AuditEvent(
                    event_type="reply_sent",
                    actor_type="System" if prepared.draft_id else "Operator",
                    actor_id=None,
                    entity_type="ticket",
                    entity_id=ticket.id,
                    correlation_id=str(uuid4()),
                    metadata_json={
                        "delivery_attempt_id": str(prepared.attempt_id),
                        "provider_message_id": result.provider_message_id,
                        "ticket_version_changed": ticket.version != prepared.expected_ticket_version,
                    },
                    created_at=datetime.now(UTC),
                )
            )
    return _reply_result(result, "Reply sent through Gmail")


async def deliver_automatic_reply(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
    *,
    ticket_id: UUID,
    draft_id: UUID,
    expected_version: int,
    automation_mode: str,
) -> ReplySendResult:
    async with session_factory() as session:
        automation_mode = await _current_automation_mode(session, settings)
        await session.rollback()
        prepared = await prepare_reply(
            session,
            ticket_id=ticket_id,
            body_text="",
            draft_id=draft_id,
            idempotency_key=f"auto-reply:{ticket_id}:v{expected_version}",
            expected_version=expected_version,
            sender_address=settings.gmail_support_email or "",
            automation_mode=automation_mode,
            automatic=True,
            sender_type="System",
        )
        if isinstance(prepared, ReplySendResult):
            return prepared
        draft = await session.get(ResponseDraft, draft_id)
        if draft is None:
            return ReplySendResult("failed", "Generated draft disappeared")
        prepared = replace(prepared, body_text=draft.body_text)
        return await execute_prepared_reply(session, settings, prepared)


async def _record_provider_failure(
    session: AsyncSession, attempt_id: UUID, code: str, summary: str
) -> DeliveryAttemptResult | None:
    from .service import record_delivery_result

    return await record_delivery_result(
        session,
        attempt_id,
        status="failed",
        error_code=code,
        error_summary=summary,
    )


async def _audit_delivery(
    session: AsyncSession,
    prepared: PreparedReply,
    status: str,
    provider_message_id: str | None,
) -> None:
    session.add(
        AuditEvent(
            event_type="reply_delivery_failed",
            actor_type="System",
            actor_id=None,
            entity_type="ticket",
            entity_id=prepared.ticket_id,
            correlation_id=str(uuid4()),
            metadata_json={
                "status": status,
                "delivery_attempt_id": str(prepared.attempt_id),
                "provider_message_id": provider_message_id,
            },
            created_at=datetime.now(UTC),
        )
    )
    await session.commit()


def _reply_result(result: DeliveryAttemptResult, detail: str) -> ReplySendResult:
    return ReplySendResult(
        _attempt_api_status(result.status),
        detail,
        result.provider_message_id,
        result.attempt_id,
    )


def _attempt_api_status(status: str) -> str:
    return {"sent": "sent", "ambiguous": "failed", "failed": "failed", "pending": "pending", "sending": "pending"}.get(status, "suppressed")


def provider_message_id(attempt: EmailDeliveryAttempt) -> str | None:
    return attempt.provider_message_id


async def _current_automation_mode(
    session: AsyncSession,
    settings: Settings,
) -> str:
    configured = await session.scalar(
        select(AutomationSetting.mode).order_by(AutomationSetting.updated_at.desc())
    )
    return configured or settings.automation_mode
