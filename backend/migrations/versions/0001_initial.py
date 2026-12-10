"""Create initial Taskflow persistence tables."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "admin_identities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("cognito_subject", sa.String(255), nullable=False),
        sa.Column("email", sa.String(320)),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "cognito_subject", name="uq_admin_identities_cognito_subject"
        ),
    )
    op.create_table(
        "customers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email_address", sa.String(320), nullable=False),
        sa.Column("display_name", sa.String(255)),
        sa.Column("last_seen_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_customers_email_address", "customers", ["email_address"])
    op.create_index(
        "uq_customers_email_address_lower",
        "customers",
        [sa.text("lower(email_address)")],
        unique=True,
    )
    op.create_table(
        "tickets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "customer_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("customers.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("gmail_thread_id", sa.String(255), nullable=False),
        sa.Column("state", sa.String(32), server_default="new", nullable=False),
        sa.Column(
            "processing_status", sa.String(32), server_default="idle", nullable=False
        ),
        sa.Column(
            "ownership_status", sa.String(32), server_default="ai", nullable=False
        ),
        sa.Column("category", sa.String(64)),
        sa.Column("priority", sa.String(16)),
        sa.Column("resolution_type", sa.String(16)),
        sa.Column("latest_message_id", postgresql.UUID(as_uuid=True)),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("last_customer_message_at", sa.DateTime(timezone=True)),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("gmail_thread_id", name="uq_tickets_gmail_thread_id"),
        sa.CheckConstraint(
            "state IN ('new', 'ai_processing', 'awaiting_customer', 'escalated', 'human_handling', 'resolved')",
            name="ck_tickets_state",
        ),
        sa.CheckConstraint(
            "processing_status IN ('idle', 'processing', 'failed')",
            name="ck_tickets_processing_status",
        ),
    )
    op.create_index(
        "ix_tickets_state_priority_updated",
        "tickets",
        ["state", "priority", "updated_at"],
    )
    op.create_table(
        "email_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "ticket_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tickets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("gmail_message_id", sa.String(255), nullable=True),
        sa.Column("gmail_thread_id", sa.String(255), nullable=False),
        sa.Column("direction", sa.String(16), nullable=False),
        sa.Column("sender_address", sa.String(320), nullable=False),
        sa.Column("subject", sa.String(998)),
        sa.Column("body_text", sa.Text(), nullable=False),
        sa.Column(
            "has_attachments", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
        sa.Column("provider_received_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "gmail_message_id", name="uq_email_messages_gmail_message_id"
        ),
    )
    op.create_index(
        "ix_email_messages_ticket_created",
        "email_messages",
        ["ticket_id", "created_at"],
    )
    op.create_table(
        "background_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("job_type", sa.String(64), nullable=False),
        sa.Column("idempotency_key", sa.String(255), nullable=False),
        sa.Column(
            "ticket_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tickets.id", ondelete="SET NULL"),
        ),
        sa.Column("status", sa.String(32), server_default="queued", nullable=False),
        sa.Column("ticket_version", sa.Integer()),
        sa.Column("priority", sa.Integer(), server_default="0", nullable=False),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default="5", nullable=False),
        sa.Column(
            "available_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("lease_owner", sa.String(255)),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True)),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True)),
        sa.Column("last_error_code", sa.String(64)),
        sa.Column("last_error_summary", sa.Text()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "job_type", "idempotency_key", name="uq_background_jobs_type_idempotency"
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'retryable', 'completed', 'dead_letter', 'superseded')",
            name="ck_background_jobs_status",
        ),
    )
    op.create_index(
        "ix_background_jobs_claimable",
        "background_jobs",
        ["status", "available_at", "priority"],
    )
    op.create_table(
        "automation_settings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("mode", sa.String(16), server_default="dry_run", nullable=False),
        sa.Column(
            "changed_by_admin_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("admin_identities.id", ondelete="RESTRICT"),
        ),
        sa.Column("change_reason", sa.Text()),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "mode IN ('live', 'dry_run', 'pause')", name="ck_automation_settings_mode"
        ),
    )
    op.create_table(
        "audit_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("actor_type", sa.String(32), nullable=False),
        sa.Column("actor_id", sa.String(255)),
        sa.Column("entity_type", sa.String(64), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True)),
        sa.Column("correlation_id", sa.String(255), nullable=False),
        sa.Column(
            "metadata_json",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_audit_events_entity_created",
        "audit_events",
        ["entity_type", "entity_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_audit_events_entity_created", table_name="audit_events")
    op.drop_table("audit_events")
    op.drop_table("automation_settings")
    op.drop_index("ix_background_jobs_claimable", table_name="background_jobs")
    op.drop_table("background_jobs")
    op.drop_index("ix_email_messages_ticket_created", table_name="email_messages")
    op.drop_table("email_messages")
    op.drop_index("ix_tickets_state_priority_updated", table_name="tickets")
    op.drop_table("tickets")
    op.drop_index("uq_customers_email_address_lower", table_name="customers")
    op.drop_index("ix_customers_email_address", table_name="customers")
    op.drop_table("customers")
    op.drop_table("admin_identities")
