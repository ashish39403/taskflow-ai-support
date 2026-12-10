"""Application service for Gmail synchronization and durable ingestion."""

from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from .models import NormalizedMessage
from .normalization import normalize_message
from .repository import IngestResult, ingest_inbound_message
from .state import load_or_create_sync_state, mark_sync_failure, mark_sync_success
from .sync import GmailCursorInvalid, sync_full_mailbox, sync_history


@dataclass(frozen=True)
class MailboxSyncResult:
    """Redacted operational result for one poller run."""

    messages_seen: int
    messages_ingested: int
    duplicates: int
    ignored_outgoing: int
    next_history_id: str
    used_full_sync: bool
    recovered_cursor: bool


async def sync_mailbox(
    service: Any,
    session: AsyncSession,
    *,
    support_address: str,
    mailbox_key: str = "support",
    max_messages: int | None = None,
) -> MailboxSyncResult:
    """Synchronize the mailbox and advance the cursor only after persistence.

    A stale Gmail cursor triggers a historical full sync. The cursor is not
    advanced when a provider or database failure occurs, so the next run can
    retry safely. Message and job idempotency are enforced by the repository
    and database constraints.
    """

    state = await load_or_create_sync_state(session, mailbox_key)
    used_full_sync = not bool(state.history_id)
    recovered_cursor = False

    try:
        if used_full_sync:
            page = (
                sync_full_mailbox(service)
                if max_messages is None
                else sync_full_mailbox(service, max_messages=max_messages)
            )
        else:
            try:
                page = sync_history(service, state.history_id or "")
            except GmailCursorInvalid:
                recovered_cursor = True
                used_full_sync = True
                await mark_sync_failure(
                    session,
                    mailbox_key=mailbox_key,
                    status="cursor_invalid",
                    error_code="GMAIL_CURSOR_INVALID",
                    error_summary="Stored Gmail history cursor was invalid; full sync required.",
                )
                page = (
                    sync_full_mailbox(service)
                    if max_messages is None
                    else sync_full_mailbox(service, max_messages=max_messages)
                )
    except Exception as exc:
        await mark_sync_failure(
            session,
            mailbox_key=mailbox_key,
            status="failed",
            error_code=type(exc).__name__,
            error_summary="Gmail synchronization failed before cursor advancement.",
        )
        raise

    ingested = 0
    duplicates = 0
    ignored_outgoing = 0
    for message in page.messages:
        normalized: NormalizedMessage = normalize_message(message, support_address)
        result: IngestResult = await ingest_inbound_message(session, normalized)
        if result.status == "ingested":
            ingested += 1
        elif result.status == "duplicate":
            duplicates += 1
        elif result.status == "ignored_outgoing":
            ignored_outgoing += 1

    await mark_sync_success(
        session,
        mailbox_key=mailbox_key,
        history_id=page.next_history_id,
    )
    return MailboxSyncResult(
        messages_seen=len(page.messages),
        messages_ingested=ingested,
        duplicates=duplicates,
        ignored_outgoing=ignored_outgoing,
        next_history_id=page.next_history_id,
        used_full_sync=used_full_sync,
        recovered_cursor=recovered_cursor,
    )
