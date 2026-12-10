"""API schemas for ticket and message reads."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CustomerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email_address: str
    display_name: str | None = None


class DeliveryRead(BaseModel):
    """Operator-safe outbound delivery state for a conversation message."""

    model_config = ConfigDict(from_attributes=True)

    sender_address: str | None = None
    status: str
    provider_message_id: str | None = None
    last_error_code: str | None = None
    attempted_at: datetime | None = None
    resolved_at: datetime | None = None
    mode: str = "dry_run"
    sent_by_type: str = "System"


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    gmail_message_id: str | None = None
    direction: str
    sender_address: str
    subject: str | None = None
    body_text: str
    has_attachments: bool
    provider_received_at: datetime | None = None
    created_at: datetime
    delivery: DeliveryRead | None = None


class TicketRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    customer_id: UUID
    gmail_thread_id: str
    state: str
    processing_status: str
    ownership_status: str
    category: str | None = None
    priority: str | None = None
    resolution_type: str | None = None
    latest_message_id: UUID | None = None
    version: int
    last_customer_message_at: datetime | None = None
    resolved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class TicketSummary(BaseModel):
    """Dashboard-safe ticket row with derived conversation fields."""

    id: UUID
    subject: str
    customer_email: str
    customer_display_name: str | None = None
    category: str | None = None
    priority: str | None = None
    state: str
    processing_status: str
    ownership_status: str
    resolution_type: str | None = None
    conversation_preview: str | None = None
    created_at: datetime
    updated_at: datetime
    last_activity_at: datetime


class TicketDetail(TicketRead):
    customer: CustomerRead
    messages: list[MessageRead]


class TicketPage(BaseModel):
    items: list[TicketSummary]
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)
    total: int = Field(ge=0)
