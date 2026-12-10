"""Durable Gmail cursor state and recovery helpers."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import GmailSyncState


async def load_or_create_sync_state(
    session: AsyncSession, mailbox_key: str = "support"
) -> GmailSyncState:
    """Return the mailbox cursor, creating the singleton row when needed."""

    state = await session.scalar(
        select(GmailSyncState).where(GmailSyncState.mailbox_key == mailbox_key)
    )
    if state is None:
        state = GmailSyncState(mailbox_key=mailbox_key)
        session.add(state)
    await session.commit()
    return state


async def mark_sync_success(
    session: AsyncSession,
    *,
    mailbox_key: str,
    history_id: str,
) -> None:
    state = await load_or_create_sync_state(session, mailbox_key)
    state.history_id = history_id
    state.sync_status = "ready"
    state.last_synced_at = datetime.now(UTC)
    state.last_error_code = None
    state.last_error_summary = None
    await session.commit()


async def mark_sync_failure(
    session: AsyncSession,
    *,
    mailbox_key: str,
    status: str,
    error_code: str,
    error_summary: str,
) -> None:
    if status not in {"cursor_invalid", "failed"}:
        raise ValueError("sync failure status must be cursor_invalid or failed")
    state = await load_or_create_sync_state(session, mailbox_key)
    state.sync_status = status
    state.last_error_code = error_code[:64]
    state.last_error_summary = error_summary[:500]
    await session.commit()
