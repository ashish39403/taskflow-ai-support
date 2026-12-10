"""Database queries for ticket reads.

The repository owns SQL shape; API routes only handle authentication and HTTP
translation. Mutating ticket workflows will be added behind a service layer.
"""

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.db.models import Customer, EmailDeliveryAttempt, EmailMessage, Ticket


async def list_tickets(
    session: AsyncSession,
    *,
    limit: int,
    offset: int,
    state: str | None = None,
    category: str | None = None,
    priority: str | None = None,
    resolution_type: str | None = None,
    processing_status: str | None = None,
    query: str | None = None,
    sort: str = "updated_at_desc",
) -> tuple[list[Ticket], int]:
    """Return the newest tickets and the matching total count."""

    filters = []
    if state:
        filters.append(Ticket.state == state)
    if category:
        filters.append(Ticket.category == category)
    if priority:
        filters.append(Ticket.priority == priority)
    if resolution_type:
        filters.append(Ticket.resolution_type == resolution_type)
    if processing_status:
        filters.append(Ticket.processing_status == processing_status)
    if query:
        pattern = f"%{query}%"
        filters.append(
            or_(
                Ticket.gmail_thread_id.ilike(pattern),
                Customer.email_address.ilike(pattern),
                Ticket.messages.any(EmailMessage.body_text.ilike(pattern)),
            )
        )

    total = await session.scalar(
        select(func.count(func.distinct(Ticket.id)))
        .join(Customer)
        .where(*filters)
    )
    order_column = {
        "updated_at_asc": Ticket.updated_at.asc(),
        "created_desc": Ticket.created_at.desc(),
        "created_asc": Ticket.created_at.asc(),
        "priority_desc": Ticket.priority.desc().nullslast(),
    }.get(sort, Ticket.updated_at.desc())
    statement = (
        select(Ticket)
        .join(Customer)
        .where(*filters)
        .options(selectinload(Ticket.customer), selectinload(Ticket.messages))
        .order_by(order_column, Ticket.id.desc())
        .offset(offset)
        .limit(limit)
    )
    result = await session.execute(statement)
    return list(result.unique().scalars().all()), int(total or 0)


async def get_ticket(session: AsyncSession, ticket_id: UUID) -> Ticket | None:
    """Load one ticket with its customer and ordered message history."""

    statement = (
        select(Ticket)
        .where(Ticket.id == ticket_id)
        .options(
            selectinload(Ticket.customer),
            selectinload(Ticket.messages)
            .selectinload(EmailMessage.delivery_attempt)
            .selectinload(EmailDeliveryAttempt.email_message),
        )
    )
    return await session.scalar(statement)
