"""Add durable worker lifecycle fields and job status constraints.

Revision ID: 0004_m5_worker
Revises: 0003_m3_customer_identity
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_m5_worker"
down_revision: str | None = "0003_m3_customer_identity"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("background_jobs", sa.Column("ticket_version", sa.Integer()))
    op.add_column(
        "background_jobs", sa.Column("started_at", sa.DateTime(timezone=True))
    )
    op.add_column(
        "background_jobs", sa.Column("completed_at", sa.DateTime(timezone=True))
    )
    op.add_column(
        "background_jobs", sa.Column("last_heartbeat_at", sa.DateTime(timezone=True))
    )
    op.create_check_constraint(
        "ck_background_jobs_status",
        "background_jobs",
        "status IN ('queued', 'running', 'retryable', 'completed', 'dead_letter', 'superseded')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_background_jobs_status", "background_jobs", type_="check"
    )
    op.drop_column("background_jobs", "last_heartbeat_at")
    op.drop_column("background_jobs", "completed_at")
    op.drop_column("background_jobs", "started_at")
    op.drop_column("background_jobs", "ticket_version")
