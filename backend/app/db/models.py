"""Initial relational model boundary for Taskflow support operations."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgresUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class AdminIdentity(TimestampMixin, Base):
    __tablename__ = "admin_identities"
    __table_args__ = (
        UniqueConstraint("cognito_subject", name="uq_admin_identities_cognito_subject"),
    )

    id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True), primary_key=True, default=uuid4
    )
    cognito_subject: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str | None] = mapped_column(String(320))
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )


class Customer(TimestampMixin, Base):
    __tablename__ = "customers"
    __table_args__ = (
        Index("ix_customers_email_address", "email_address"),
        Index(
            "uq_customers_email_address_lower",
            text("lower(email_address)"),
            unique=True,
        ),
    )

    id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True), primary_key=True, default=uuid4
    )
    email_address: Mapped[str] = mapped_column(String(320), nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(255))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    tickets: Mapped[list[Ticket]] = relationship(back_populates="customer")


class Ticket(TimestampMixin, Base):
    __tablename__ = "tickets"
    __table_args__ = (
        UniqueConstraint("gmail_thread_id", name="uq_tickets_gmail_thread_id"),
        CheckConstraint(
            "state IN ('new', 'ai_processing', 'awaiting_customer', 'escalated', 'human_handling', 'resolved')",
            name="ck_tickets_state",
        ),
        CheckConstraint(
            "processing_status IN ('idle', 'processing', 'succeeded', 'failed', 'retryable_failed')",
            name="ck_tickets_processing_status",
        ),
        Index("ix_tickets_state_priority_updated", "state", "priority", "updated_at"),
    )

    id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True), primary_key=True, default=uuid4
    )
    customer_id: Mapped[UUID] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False
    )
    gmail_thread_id: Mapped[str] = mapped_column(String(255), nullable=False)
    state: Mapped[str] = mapped_column(
        String(32), nullable=False, default="new", server_default="new"
    )
    processing_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="idle", server_default="idle"
    )
    ownership_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="ai", server_default="ai"
    )
    category: Mapped[str | None] = mapped_column(String(64))
    priority: Mapped[str | None] = mapped_column(String(16))
    resolution_type: Mapped[str | None] = mapped_column(String(16))
    latest_message_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True))
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    last_customer_message_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    customer: Mapped[Customer] = relationship(back_populates="tickets")
    messages: Mapped[list[EmailMessage]] = relationship(back_populates="ticket")


class EmailMessage(TimestampMixin, Base):
    __tablename__ = "email_messages"
    __table_args__ = (
        UniqueConstraint("gmail_message_id", name="uq_email_messages_gmail_message_id"),
        Index("ix_email_messages_ticket_created", "ticket_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True), primary_key=True, default=uuid4
    )
    ticket_id: Mapped[UUID] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False
    )
    gmail_message_id: Mapped[str | None] = mapped_column(String(255))
    gmail_thread_id: Mapped[str] = mapped_column(String(255), nullable=False)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)
    sender_address: Mapped[str] = mapped_column(String(320), nullable=False)
    subject: Mapped[str | None] = mapped_column(String(998))
    body_text: Mapped[str] = mapped_column(Text, nullable=False)
    has_attachments: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    provider_received_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    ticket: Mapped[Ticket] = relationship(back_populates="messages")
    delivery_attempt: Mapped[EmailDeliveryAttempt | None] = relationship(
        back_populates="email_message", uselist=False
    )

    @property
    def delivery(self) -> EmailDeliveryAttempt | None:
        """Expose the delivery ledger under the API's conversation shape."""

        return self.delivery_attempt


class GmailSyncState(TimestampMixin, Base):
    """Durable cursor and recovery state for one Gmail mailbox."""

    __tablename__ = "gmail_sync_state"
    __table_args__ = (
        UniqueConstraint("mailbox_key", name="uq_gmail_sync_state_mailbox_key"),
        CheckConstraint(
            "sync_status IN ('ready', 'cursor_invalid', 'failed')",
            name="ck_gmail_sync_state_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True), primary_key=True, default=uuid4
    )
    mailbox_key: Mapped[str] = mapped_column(
        String(255), nullable=False, default="support", server_default="support"
    )
    history_id: Mapped[str | None] = mapped_column(String(255))
    sync_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="ready", server_default="ready"
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error_code: Mapped[str | None] = mapped_column(String(64))
    last_error_summary: Mapped[str | None] = mapped_column(Text)


class EmailDeliveryAttempt(TimestampMixin, Base):
    """Durable outbound delivery ledger with explicit ambiguity handling."""

    __tablename__ = "email_delivery_attempts"
    __table_args__ = (
        UniqueConstraint(
            "idempotency_key", name="uq_email_delivery_attempts_idempotency_key"
        ),
        UniqueConstraint(
            "email_message_id", name="uq_email_delivery_attempts_email_message_id"
        ),
        CheckConstraint(
            "status IN ('pending', 'sending', 'sent', 'ambiguous', 'failed')",
            name="ck_email_delivery_attempts_status",
        ),
        Index("ix_email_delivery_attempts_ticket_created", "ticket_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True), primary_key=True, default=uuid4
    )
    ticket_id: Mapped[UUID] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False
    )
    email_message_id: Mapped[UUID] = mapped_column(
        ForeignKey("email_messages.id", ondelete="CASCADE"), nullable=False
    )
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False)
    recipient_address: Mapped[str] = mapped_column(String(320), nullable=False)
    delivery_mode: Mapped[str] = mapped_column(
        String(16), nullable=False, default="dry_run", server_default="dry_run"
    )
    sender_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="System", server_default="System"
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", server_default="pending"
    )
    attempt_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    provider_message_id: Mapped[str | None] = mapped_column(String(255))
    attempted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error_code: Mapped[str | None] = mapped_column(String(64))
    last_error_summary: Mapped[str | None] = mapped_column(Text)

    ticket: Mapped[Ticket] = relationship()
    email_message: Mapped[EmailMessage] = relationship(back_populates="delivery_attempt")

    @property
    def sender_address(self) -> str | None:
        return self.email_message.sender_address if self.email_message is not None else None

    @property
    def mode(self) -> str:
        return self.delivery_mode

    @property
    def sent_by_type(self) -> str:
        return self.sender_type


class BackgroundJob(TimestampMixin, Base):
    __tablename__ = "background_jobs"
    __table_args__ = (
        UniqueConstraint(
            "job_type", "idempotency_key", name="uq_background_jobs_type_idempotency"
        ),
        Index("ix_background_jobs_claimable", "status", "available_at", "priority"),
        CheckConstraint(
            "status IN ('queued', 'running', 'retryable', 'completed', 'dead_letter', 'superseded')",
            name="ck_background_jobs_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True), primary_key=True, default=uuid4
    )
    job_type: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False)
    ticket_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("tickets.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="queued", server_default="queued"
    )
    ticket_version: Mapped[int | None] = mapped_column(Integer)
    priority: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    attempt_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    max_attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=5, server_default="5"
    )
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    lease_owner: Mapped[str | None] = mapped_column(String(255))
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    last_error_code: Mapped[str | None] = mapped_column(String(64))
    last_error_summary: Mapped[str | None] = mapped_column(Text)


class AutomationSetting(TimestampMixin, Base):
    __tablename__ = "automation_settings"

    id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True), primary_key=True, default=uuid4
    )
    mode: Mapped[str] = mapped_column(
        String(16), nullable=False, default="dry_run", server_default="dry_run"
    )
    changed_by_admin_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("admin_identities.id", ondelete="RESTRICT")
    )
    change_reason: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )


class ResponseDraft(TimestampMixin, Base):
    """Versioned AI or operator draft; never implies delivery."""

    __tablename__ = "response_drafts"
    __table_args__ = (
        CheckConstraint(
            "draft_status IN ('draft', 'sent', 'discarded')",
            name="ck_response_drafts_status",
        ),
        Index("ix_response_drafts_ticket_updated", "ticket_id", "updated_at"),
    )

    id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True), primary_key=True, default=uuid4
    )
    ticket_id: Mapped[UUID] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False
    )
    created_by_type: Mapped[str] = mapped_column(String(16), nullable=False)
    created_by_admin_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("admin_identities.id", ondelete="SET NULL")
    )
    body_text: Mapped[str] = mapped_column(Text, nullable=False)
    source_reference_ids: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )
    evidence_json: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )
    draft_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="draft", server_default="draft"
    )
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    warnings_json: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        Index(
            "ix_audit_events_entity_created", "entity_type", "entity_id", "created_at"
        ),
    )

    id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True), primary_key=True, default=uuid4
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[str | None] = mapped_column(String(255))
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True))
    correlation_id: Mapped[str] = mapped_column(String(255), nullable=False)
    metadata_json: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
