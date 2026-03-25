"""add after sales rejection reason

Revision ID: 8edabcc189f2
Revises: 3bce52eb994e
Create Date: 2026-03-24 22:50:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "8edabcc189f2"
down_revision: Union[str, None] = "3bce52eb994e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("after_sales_orders", sa.Column("rejection_reason", sa.String(length=500), nullable=True))


def downgrade() -> None:
    op.drop_column("after_sales_orders", "rejection_reason")
