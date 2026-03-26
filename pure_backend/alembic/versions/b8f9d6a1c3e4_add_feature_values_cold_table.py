"""add feature values cold table

Revision ID: b8f9d6a1c3e4
Revises: ab12cd34ef56
Create Date: 2026-03-26 10:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "b8f9d6a1c3e4"
down_revision: Union[str, None] = "ab12cd34ef56"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "feature_values_cold",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("feature_id", sa.Integer(), nullable=False),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("entity_id", sa.String(length=255), nullable=False),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lineage", sa.JSON(), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["feature_id"], ["feature_definitions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_feature_values_cold_id"), "feature_values_cold", ["id"], unique=False)
    op.create_index(op.f("ix_feature_values_cold_feature_id"), "feature_values_cold", ["feature_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_feature_values_cold_feature_id"), table_name="feature_values_cold")
    op.drop_index(op.f("ix_feature_values_cold_id"), table_name="feature_values_cold")
    op.drop_table("feature_values_cold")
