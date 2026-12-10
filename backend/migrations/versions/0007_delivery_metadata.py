"""Persist delivery mode and sender type for conversation status."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_delivery_metadata"
down_revision: str | None = "0006_response_drafts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "email_delivery_attempts",
        sa.Column("delivery_mode", sa.String(length=16), nullable=False, server_default="dry_run"),
    )
    op.add_column(
        "email_delivery_attempts",
        sa.Column("sender_type", sa.String(length=16), nullable=False, server_default="System"),
    )


def downgrade() -> None:
    op.drop_column("email_delivery_attempts", "sender_type")
    op.drop_column("email_delivery_attempts", "delivery_mode")
