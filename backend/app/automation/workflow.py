"""Mode-aware worker handler for classification, routing, drafting, and delivery."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from backend.app.config import Settings
from backend.app.db.models import AuditEvent, AutomationSetting, Ticket
from backend.app.drafts.service import DraftProviderError, generate_ticket_draft
from backend.app.email_delivery.workflow import deliver_automatic_reply
from backend.app.jobs.errors import PermanentJobError, RetryableJobError
from backend.app.jobs.repository import JobLease

from .classification import classify_message
from .policy import route_message


def build_workflow_handler(
    session_factory: async_sessionmaker[AsyncSession], settings: Settings
):
    async def handle(lease: JobLease) -> None:
        if lease.job_type != "process_inbound_email":
            raise PermanentJobError(f"Unsupported job type: {lease.job_type}")
        if lease.ticket_id is None or lease.ticket_version is None:
            raise PermanentJobError("Inbound processing job is missing ticket context")

        should_generate_draft = False
        expected_ticket_version = 0
        async with session_factory() as session, session.begin():
            ticket = await session.scalar(
                select(Ticket)
                .where(Ticket.id == lease.ticket_id)
                .options(selectinload(Ticket.messages))
                .with_for_update()
            )
            if ticket is None:
                raise PermanentJobError("Ticket for inbound job no longer exists")
            if ticket.version != lease.ticket_version:
                raise PermanentJobError("Ticket version changed before processing")

            inbound_messages = [
                message for message in ticket.messages if message.direction == "inbound"
            ]
            if not inbound_messages:
                raise PermanentJobError("Inbound job has no customer message")
            latest = max(inbound_messages, key=lambda message: message.created_at)
            classification = classify_message(latest.subject, latest.body_text)
            configured_mode = await session.scalar(
                select(AutomationSetting.mode).order_by(AutomationSetting.updated_at.desc())
            )
            automation_mode = configured_mode or settings.automation_mode
            decision = route_message(
                classification,
                has_attachments=latest.has_attachments,
                automation_mode=automation_mode,
            )

            if decision.route == "hold":
                raise RetryableJobError(decision.reason_detail)

            ticket.processing_status = "succeeded"
            ticket.category = classification.category
            ticket.priority = classification.priority
            ticket.version += 1
            if decision.route == "escalate":
                ticket.state = "escalated"
                ticket.ownership_status = "human"
            else:
                ticket.state = "new"
                ticket.ownership_status = "ai"
                should_generate_draft = True
            expected_ticket_version = ticket.version

            metadata = {
                "category": classification.category,
                "priority": classification.priority,
                "confidence": classification.confidence,
                "matched_signals": list(classification.matched_signals),
                "route": decision.route,
                "reason_code": decision.reason_code,
                "autonomous_eligible": decision.autonomous_eligible,
                "processing_mode": automation_mode,
                "ticket_version": ticket.version,
                "source": "deterministic_baseline_v1",
            }
            session.add(
                AuditEvent(
                    event_type="ticket_classified_and_routed",
                    actor_type="System",
                    actor_id=None,
                    entity_type="ticket",
                    entity_id=ticket.id,
                    correlation_id=str(uuid4()),
                    metadata_json=metadata,
                    created_at=datetime.now(UTC),
                )
            )

        if should_generate_draft:
            try:
                async with session_factory() as draft_session:
                    draft = await generate_ticket_draft(
                        draft_session,
                        settings,
                        lease.ticket_id,
                    )
                if automation_mode.lower() == "live":
                    await deliver_automatic_reply(
                        session_factory,
                        settings,
                        ticket_id=lease.ticket_id,
                        draft_id=draft.id,
                        expected_version=expected_ticket_version,
                        automation_mode=automation_mode,
                    )
            except DraftProviderError as exc:
                # Classification remains durable and the ticket stays visible;
                # the failed provider call is auditable and never sends email.
                async with session_factory() as audit_session:
                    audit_session.add(
                        AuditEvent(
                            event_type="response_draft_generation_failed",
                            actor_type="System",
                            actor_id=None,
                            entity_type="ticket",
                            entity_id=lease.ticket_id,
                            correlation_id=str(uuid4()),
                            metadata_json={
                                "reason": str(exc),
                                "processing_mode": settings.automation_mode,
                            },
                            created_at=datetime.now(UTC),
                        )
                    )
                    await audit_session.commit()

    return handle
