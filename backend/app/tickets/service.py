"""Transactional operator actions for ticket ownership and resolution."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import AuditEvent, Ticket


async def _locked_ticket(session: AsyncSession, ticket_id: UUID) -> Ticket:
    ticket = await session.scalar(
        select(Ticket).where(Ticket.id == ticket_id).with_for_update()
    )
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    return ticket


def _audit(
    *,
    event_type: str,
    ticket: Ticket,
    actor_id: str,
    reason: str | None,
) -> AuditEvent:
    metadata: dict[str, object] = {"ticket_version": ticket.version}
    if reason:
        metadata["reason"] = reason[:500]
    return AuditEvent(
        event_type=event_type,
        actor_type="Operator",
        actor_id=actor_id,
        entity_type="ticket",
        entity_id=ticket.id,
        correlation_id=str(uuid4()),
        metadata_json=metadata,
        created_at=datetime.now(UTC),
    )


async def take_control(
    session: AsyncSession,
    *,
    ticket_id: UUID,
    actor_id: str,
    reason: str | None = None,
) -> None:
    ticket = await _locked_ticket(session, ticket_id)
    if ticket.state == "resolved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Resolved tickets cannot be taken over",
        )
    ticket.ownership_status = "human"
    ticket.state = "human_handling"
    ticket.version += 1
    session.add(
        _audit(
            event_type="ticket_taken_control",
            ticket=ticket,
            actor_id=actor_id,
            reason=reason,
        )
    )


async def release_control(
    session: AsyncSession,
    *,
    ticket_id: UUID,
    actor_id: str,
    reason: str | None = None,
) -> None:
    ticket = await _locked_ticket(session, ticket_id)
    if ticket.state == "resolved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Resolved tickets cannot be released",
        )
    ticket.ownership_status = "ai"
    ticket.state = "new"
    ticket.version += 1
    session.add(
        _audit(
            event_type="ticket_released_control",
            ticket=ticket,
            actor_id=actor_id,
            reason=reason,
        )
    )


async def resolve_ticket(
    session: AsyncSession,
    *,
    ticket_id: UUID,
    actor_id: str,
    expected_version: int | None = None,
    note: str | None = None,
) -> None:
    ticket = await _locked_ticket(session, ticket_id)
    if expected_version is not None and ticket.version != expected_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ticket changed; refresh before resolving",
        )
    if ticket.state == "resolved":
        return
    ticket.state = "resolved"
    ticket.ownership_status = "human"
    ticket.resolution_type = "human"
    ticket.resolved_at = datetime.now(UTC)
    ticket.version += 1
    session.add(
        _audit(
            event_type="ticket_resolved",
            ticket=ticket,
            actor_id=actor_id,
            reason=note,
        )
    )
