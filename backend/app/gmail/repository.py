"""Transactional Gmail-to-ticket persistence."""

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import BackgroundJob, Customer, EmailMessage, Ticket

from .models import NormalizedMessage


@dataclass(frozen=True)
class IngestResult:
    """Outcome of one idempotent inbound-message ingestion attempt."""

    status: str
    ticket_id: str | None = None
    message_id: str | None = None
    job_id: str | None = None


async def ingest_inbound_message(
    session: AsyncSession,
    message: NormalizedMessage,
) -> IngestResult:
    """Persist one inbound message, ticket association, and processing job.

    The caller supplies an open session. This function owns one transaction so
    a message can never commit without its ticket and idempotent job record.
    Outgoing messages are deliberately ignored before persistence.
    """

    if message.is_outgoing:
        return IngestResult(status="ignored_outgoing")
    if message.is_spam:
        return IngestResult(status="ignored_spam")

    async with session.begin():
        existing_message = await session.scalar(
            select(EmailMessage).where(
                EmailMessage.gmail_message_id == message.message_id
            )
        )
        if existing_message is not None:
            return IngestResult(
                status="duplicate",
                ticket_id=str(existing_message.ticket_id),
                message_id=str(existing_message.id),
            )

        customer = await session.scalar(
            select(Customer).where(
                func.lower(Customer.email_address) == message.sender_address.casefold()
            )
        )
        if customer is None:
            await session.execute(
                pg_insert(Customer)
                .values(email_address=message.sender_address)
                .on_conflict_do_nothing(
                    index_elements=[func.lower(Customer.email_address)]
                )
            )
            customer = await session.scalar(
                select(Customer).where(
                    func.lower(Customer.email_address)
                    == message.sender_address.casefold()
                )
            )
            if customer is None:
                raise RuntimeError("Customer identity could not be persisted")

        ticket = await session.scalar(
            select(Ticket).where(Ticket.gmail_thread_id == message.thread_id)
        )
        if ticket is None:
            ticket = Ticket(
                customer_id=customer.id,
                gmail_thread_id=message.thread_id,
                state="escalated" if message.has_attachments else "new",
                processing_status="idle",
                ownership_status="human" if message.has_attachments else "ai",
                version=1,
                last_customer_message_at=message.received_at,
            )
            session.add(ticket)
            await session.flush()
        else:
            ticket.customer_id = customer.id
            ticket.last_customer_message_at = message.received_at
            ticket.version += 1
            if ticket.state == "resolved":
                ticket.state = "new"
                ticket.resolved_at = None
            if message.has_attachments:
                ticket.state = "escalated"
                ticket.ownership_status = "human"

        email_message = EmailMessage(
            ticket_id=ticket.id,
            gmail_message_id=message.message_id,
            gmail_thread_id=message.thread_id,
            direction="inbound",
            sender_address=message.sender_address,
            subject=message.subject,
            body_text=message.body_text,
            has_attachments=message.has_attachments,
            provider_received_at=message.received_at,
        )
        session.add(email_message)
        await session.flush()
        ticket.latest_message_id = email_message.id

        job = BackgroundJob(
            job_type="process_inbound_email",
            idempotency_key=message.message_id,
            ticket_id=ticket.id,
            ticket_version=ticket.version,
        )
        session.add(job)
        await session.flush()

        return IngestResult(
            status="ingested",
            ticket_id=str(ticket.id),
            message_id=str(email_message.id),
            job_id=str(job.id),
        )
