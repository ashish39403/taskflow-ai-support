"""Add case-insensitive customer identity uniqueness.

Revision ID: 0003_m3_customer_identity
Revises: 0002_m3_ticket_email
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_m3_customer_identity"
down_revision: str | None = "0002_m3_ticket_email"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "uq_customers_email_address_lower",
        "customers",
        [sa.text("lower(email_address)")],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_customers_email_address_lower", table_name="customers")
