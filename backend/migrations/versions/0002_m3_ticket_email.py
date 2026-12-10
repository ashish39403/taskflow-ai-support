"""Add durable Gmail cursor and outbound delivery ledgers.

Revision ID: 0002_m3_ticket_email
Revises: 0001_initial
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_m3_ticket_email"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "email_messages",
        "gmail_message_id",
        existing_type=sa.String(length=255),
        nullable=True,
    )

    op.create_table(
        "gmail_sync_state",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("mailbox_key", sa.String(length=255), nullable=False),
        sa.Column("history_id", sa.String(length=255)),
        sa.Column("sync_status", sa.String(length=32), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True)),
        sa.Column("last_error_code", sa.String(length=64)),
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
        sa.CheckConstraint(
            "sync_status IN ('ready', 'cursor_invalid', 'failed')",
            name="ck_gmail_sync_state_status",
        ),
        sa.UniqueConstraint("mailbox_key", name="uq_gmail_sync_state_mailbox_key"),
    )

    op.create_table(
        "email_delivery_attempts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "ticket_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tickets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "email_message_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("email_messages.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("idempotency_key", sa.String(length=255), nullable=False),
        sa.Column("recipient_address", sa.String(length=320), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("provider_message_id", sa.String(length=255)),
        sa.Column("attempted_at", sa.DateTime(timezone=True)),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        sa.Column("last_error_code", sa.String(length=64)),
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
        sa.CheckConstraint(
            "status IN ('pending', 'sending', 'sent', 'ambiguous', 'failed')",
            name="ck_email_delivery_attempts_status",
        ),
        sa.UniqueConstraint(
            "idempotency_key", name="uq_email_delivery_attempts_idempotency_key"
        ),
        sa.UniqueConstraint(
            "email_message_id", name="uq_email_delivery_attempts_email_message_id"
        ),
    )
    op.create_index(
        "ix_email_delivery_attempts_ticket_created",
        "email_delivery_attempts",
        ["ticket_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_email_delivery_attempts_ticket_created",
        table_name="email_delivery_attempts",
    )
    op.drop_table("email_delivery_attempts")
    op.drop_table("gmail_sync_state")
    op.alter_column(
        "email_messages",
        "gmail_message_id",
        existing_type=sa.String(length=255),
        nullable=False,
    )
