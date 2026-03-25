"""add promotion rules

Revision ID: 5a8de93666af
Revises: 3cf44f0d1460
Create Date: 2026-03-24 15:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "5a8de93666af"
down_revision: Union[str, None] = "3cf44f0d1460"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


promotion_type_enum = sa.Enum(
    "spend_and_save",
    "buy_and_get_free",
    "tiered_pricing",
    "purchase_limit",
    name="promotion_type",
    native_enum=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    promotion_type_enum.create(bind, checkfirst=True)

    op.create_table(
        "promotion_rules",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("type", promotion_type_enum, nullable=False),
        sa.Column("conditions", sa.JSON(), nullable=False),
        sa.Column("discount_value", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("priority", sa.Integer(), nullable=False, server_default=sa.text("100")),
        sa.Column("start_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_promotion_rules_id"), "promotion_rules", ["id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_promotion_rules_id"), table_name="promotion_rules")
    op.drop_table("promotion_rules")

    bind = op.get_bind()
    promotion_type_enum.drop(bind, checkfirst=True)
