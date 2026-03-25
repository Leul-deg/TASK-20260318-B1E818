"""add features analytics config tables

Revision ID: 6ad43d93af37
Revises: 2cc412b6fb2d
Create Date: 2026-03-25 09:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "6ad43d93af37"
down_revision: Union[str, None] = "2cc412b6fb2d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


feature_calculation_type_enum = sa.Enum(
    "sliding_window",
    "frequency",
    "correlation",
    name="feature_calculation_type",
    native_enum=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    feature_calculation_type_enum.create(bind, checkfirst=True)

    op.create_table(
        "feature_definitions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("calculation_type", feature_calculation_type_enum, nullable=False),
        sa.Column("parameters", sa.JSON(), nullable=False),
        sa.Column("ttl_seconds", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index(op.f("ix_feature_definitions_id"), "feature_definitions", ["id"], unique=False)

    op.create_table(
        "feature_values",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("feature_id", sa.Integer(), nullable=False),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("entity_id", sa.String(length=255), nullable=False),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lineage", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(["feature_id"], ["feature_definitions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_feature_values_id"), "feature_values", ["id"], unique=False)
    op.create_index(op.f("ix_feature_values_feature_id"), "feature_values", ["feature_id"], unique=False)

    op.create_table(
        "operation_configs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(length=255), nullable=False),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("rollout_percentage", sa.Integer(), nullable=False, server_default=sa.text("100")),
        sa.Column("previous_value", sa.JSON(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key"),
    )
    op.create_index(op.f("ix_operation_configs_id"), "operation_configs", ["id"], unique=False)
    op.create_index(op.f("ix_operation_configs_key"), "operation_configs", ["key"], unique=True)


def downgrade() -> None:
    op.drop_index(op.f("ix_operation_configs_key"), table_name="operation_configs")
    op.drop_index(op.f("ix_operation_configs_id"), table_name="operation_configs")
    op.drop_table("operation_configs")

    op.drop_index(op.f("ix_feature_values_feature_id"), table_name="feature_values")
    op.drop_index(op.f("ix_feature_values_id"), table_name="feature_values")
    op.drop_table("feature_values")

    op.drop_index(op.f("ix_feature_definitions_id"), table_name="feature_definitions")
    op.drop_table("feature_definitions")

    bind = op.get_bind()
    feature_calculation_type_enum.drop(bind, checkfirst=True)
