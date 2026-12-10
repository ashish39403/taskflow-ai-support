from datetime import UTC, datetime
from uuid import uuid4

from backend.app.db.models import EmailDeliveryAttempt, EmailMessage
from backend.app.tickets.schemas import MessageRead


def test_message_read_exposes_delivery_ledger() -> None:
    now = datetime.now(UTC)
    message = EmailMessage(
        id=uuid4(),
        ticket_id=uuid4(),
        gmail_message_id="gmail-outbound-1",
        gmail_thread_id="thread-1",
        direction="outbound",
        sender_address="support@example.com",
        subject="Re: Help",
        body_text="Reply body",
        has_attachments=False,
        created_at=now,
        updated_at=now,
    )
    attempt = EmailDeliveryAttempt(
        id=uuid4(),
        ticket_id=message.ticket_id,
        email_message_id=message.id,
        idempotency_key="ticket-1:reply-1",
        recipient_address="customer@example.com",
        delivery_mode="live",
        sender_type="System",
        status="sent",
        provider_message_id="gmail-provider-1",
    )
    message.delivery_attempt = attempt
    attempt.email_message = message

    read = MessageRead.model_validate(message)

    assert read.delivery is not None
    assert read.delivery.status == "sent"
    assert read.delivery.provider_message_id == "gmail-provider-1"
    assert read.delivery.sender_address == "support@example.com"
    assert read.delivery.mode == "live"
    assert read.delivery.sent_by_type == "System"
