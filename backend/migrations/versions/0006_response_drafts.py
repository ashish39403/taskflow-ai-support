"""Add versioned response drafts for M6/M7."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_response_drafts"
down_revision: str | None = "0005_m6_processing_status"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "response_drafts",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("ticket_id", sa.UUID(), nullable=False),
        sa.Column("created_by_type", sa.String(length=16), nullable=False),
        sa.Column("created_by_admin_id", sa.UUID(), nullable=True),
        sa.Column("body_text", sa.Text(), nullable=False),
        sa.Column("source_reference_ids", sa.JSON(), nullable=False),
        sa.Column("evidence_json", sa.JSON(), nullable=False),
        sa.Column("draft_status", sa.String(length=16), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("warnings_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_admin_id"], ["admin_identities.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["ticket_id"], ["tickets.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "draft_status IN ('draft', 'sent', 'discarded')",
            name="ck_response_drafts_status",
        ),
    )
    op.create_index(
        "ix_response_drafts_ticket_updated",
        "response_drafts",
        ["ticket_id", "updated_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_response_drafts_ticket_updated", table_name="response_drafts")
    op.drop_table("response_drafts")
