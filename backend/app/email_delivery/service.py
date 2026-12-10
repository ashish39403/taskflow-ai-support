"""Outbound delivery ledger and Gmail delivery boundary."""

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import EmailDeliveryAttempt, EmailMessage
from backend.app.gmail.sender import GmailSendError, send_message


@dataclass(frozen=True)
class DeliveryAttemptResult:
    status: str
    attempt_id: str
    message_id: str
    idempotency_key: str
    provider_message_id: str | None = None


async def create_delivery_attempt(
    session: AsyncSession,
    *,
    ticket_id: UUID,
    gmail_thread_id: str,
    sender_address: str,
    recipient_address: str,
    subject: str | None,
    body_text: str,
    idempotency_key: str,
) -> DeliveryAttemptResult:
    """Create one outbound message and its idempotent pending attempt."""

    existing = await session.scalar(
        select(EmailDeliveryAttempt).where(
            EmailDeliveryAttempt.idempotency_key == idempotency_key
        )
    )
    if existing is not None:
        await session.commit()
        return DeliveryAttemptResult(
            status="duplicate",
            attempt_id=str(existing.id),
            message_id=str(existing.email_message_id),
            idempotency_key=existing.idempotency_key,
        )

    message = EmailMessage(
        ticket_id=ticket_id,
        gmail_message_id=None,
        gmail_thread_id=gmail_thread_id,
        direction="outbound",
        sender_address=sender_address,
        subject=subject,
        body_text=body_text,
        has_attachments=False,
    )
    session.add(message)
    await session.flush()

    attempt = EmailDeliveryAttempt(
        ticket_id=ticket_id,
        email_message_id=message.id,
        idempotency_key=idempotency_key,
        recipient_address=recipient_address,
        status="pending",
        attempt_count=0,
    )
    session.add(attempt)
    await session.flush()
    await session.commit()
    return DeliveryAttemptResult(
        status="created",
        attempt_id=str(attempt.id),
        message_id=str(message.id),
        idempotency_key=idempotency_key,
    )


async def mark_delivery_started(
    session: AsyncSession, attempt_id: UUID
) -> DeliveryAttemptResult | None:
    """Move a pending attempt to sending and increment its attempt counter."""

    attempt = await session.get(
        EmailDeliveryAttempt,
        attempt_id,
        with_for_update=True,
    )
    if attempt is None:
        await session.commit()
        return None
    if attempt.status in {"sent", "failed", "ambiguous", "sending"}:
        await session.commit()
        return _result(attempt)
    attempt.status = "sending"
    attempt.attempt_count += 1
    attempt.attempted_at = datetime.now(UTC)
    await session.commit()
    return _result(attempt)


async def recover_stale_sending_attempts(
    session: AsyncSession,
    *,
    stale_after_seconds: int = 300,
) -> int:
    """Fence crashed provider calls before any future retry is considered."""

    cutoff = datetime.now(UTC) - timedelta(seconds=stale_after_seconds)
    result = await session.execute(
        update(EmailDeliveryAttempt)
        .where(
            EmailDeliveryAttempt.status == "sending",
            EmailDeliveryAttempt.attempted_at.is_not(None),
            EmailDeliveryAttempt.attempted_at < cutoff,
        )
        .values(
            status="ambiguous",
            last_error_code="STALE_SENDING_ATTEMPT",
            last_error_summary=(
                "The process stopped after provider submission began; verify Gmail "
                "before reconciliation or another send."
            ),
            resolved_at=None,
        )
    )
    await session.commit()
    return int(result.rowcount or 0)


async def deliver_with_gmail(
    session: AsyncSession,
    gmail_service: object,
    attempt_id: UUID,
    *,
    sender_address: str,
    recipient_address: str,
    subject: str,
    body_text: str,
    gmail_thread_id: str,
    in_reply_to: str | None = None,
) -> DeliveryAttemptResult | None:
    """Send a prepared attempt without holding a database transaction."""

    started = await mark_delivery_started(session, attempt_id)
    if started is None or started.status != "sending":
        return started
    try:
        provider_message_id = await asyncio.to_thread(
            send_message,
            gmail_service,
            sender_address=sender_address,
            recipient_address=recipient_address,
            subject=subject,
            body_text=body_text,
            thread_id=gmail_thread_id,
            in_reply_to=in_reply_to,
        )
    except GmailSendError as exc:
        return await record_delivery_result(
            session,
            attempt_id,
            status="ambiguous" if exc.ambiguous else "failed",
            error_code="GMAIL_SEND_AMBIGUOUS" if exc.ambiguous else "GMAIL_SEND_FAILED",
            error_summary=str(exc),
        )
    return await record_delivery_result(
        session,
        attempt_id,
        status="sent",
        provider_message_id=provider_message_id,
    )


async def record_delivery_result(
    session: AsyncSession,
    attempt_id: UUID,
    *,
    status: str,
    provider_message_id: str | None = None,
    error_code: str | None = None,
    error_summary: str | None = None,
) -> DeliveryAttemptResult | None:
    """Persist a provider result, retaining ambiguous outcomes for review."""

    if status not in {"sent", "ambiguous", "failed"}:
        raise ValueError("delivery result must be sent, ambiguous, or failed")
    attempt = await session.get(EmailDeliveryAttempt, attempt_id)
    if attempt is None:
        await session.commit()
        return None

    attempt.status = status
    attempt.provider_message_id = provider_message_id
    attempt.last_error_code = error_code[:64] if error_code else None
    attempt.last_error_summary = error_summary[:500] if error_summary else None
    attempt.resolved_at = datetime.now(UTC) if status != "ambiguous" else None
    if status == "sent" and provider_message_id:
        message = await session.get(EmailMessage, attempt.email_message_id)
        if message is not None:
            message.gmail_message_id = provider_message_id
    await session.commit()
    return _result(attempt)


async def reconcile_delivery_attempt(
    session: AsyncSession,
    attempt_id: UUID,
    *,
    provider_message_id: str,
) -> DeliveryAttemptResult | None:
    """Resolve an ambiguous attempt only after an explicit provider check."""

    attempt = await session.get(EmailDeliveryAttempt, attempt_id)
    if attempt is None:
        await session.commit()
        return None
    if attempt.status == "sent":
        await session.commit()
        return _result(attempt)
    if attempt.status != "ambiguous":
        raise ValueError("only ambiguous delivery attempts can be reconciled")
    attempt.status = "sent"
    attempt.provider_message_id = provider_message_id
    attempt.resolved_at = datetime.now(UTC)
    message = await session.get(EmailMessage, attempt.email_message_id)
    if message is not None:
        message.gmail_message_id = provider_message_id
    await session.commit()
    return _result(attempt)


def _result(attempt: EmailDeliveryAttempt) -> DeliveryAttemptResult:
    return DeliveryAttemptResult(
        status=attempt.status,
        attempt_id=str(attempt.id),
        message_id=str(attempt.email_message_id),
        idempotency_key=attempt.idempotency_key,
        provider_message_id=attempt.provider_message_id,
    )
