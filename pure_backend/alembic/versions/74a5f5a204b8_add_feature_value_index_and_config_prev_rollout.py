"""add feature value index and config prev rollout

Revision ID: 74a5f5a204b8
Revises: 6ad43d93af37
Create Date: 2026-03-25 09:25:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "74a5f5a204b8"
down_revision: Union[str, None] = "6ad43d93af37"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_feature_values_feature_entity",
        "feature_values",
        ["feature_id", "entity_type", "entity_id"],
        unique=False,
    )

    op.add_column("operation_configs", sa.Column("previous_rollout_percentage", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("operation_configs", "previous_rollout_percentage")
    op.drop_index("ix_feature_values_feature_entity", table_name="feature_values")
