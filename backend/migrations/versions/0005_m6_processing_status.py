"""Expand ticket processing outcomes for the M6 workflow."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_m6_processing_status"
down_revision: str | None = "0004_m5_worker"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint(
        "ck_tickets_processing_status", "tickets", type_="check"
    )
    op.create_check_constraint(
        "ck_tickets_processing_status",
        "tickets",
        "processing_status IN ('idle', 'processing', 'succeeded', 'failed', 'retryable_failed')",
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE tickets SET processing_status = 'idle' "
            "WHERE processing_status IN ('succeeded', 'retryable_failed')"
        )
    )
    op.drop_constraint(
        "ck_tickets_processing_status", "tickets", type_="check"
    )
    op.create_check_constraint(
        "ck_tickets_processing_status",
        "tickets",
        "processing_status IN ('idle', 'processing', 'failed')",
    )
