"""add payment records

Revision ID: c8a7f03de213
Revises: b4c7f6e2aa01
Create Date: 2026-03-24 16:55:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c8a7f03de213"
down_revision: Union[str, None] = "b4c7f6e2aa01"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


payment_method_enum = sa.Enum(
    "cash",
    "bank_card",
    "stored_value",
    name="payment_method",
    native_enum=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    payment_method_enum.create(bind, checkfirst=True)

    op.create_table(
        "payment_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("method", payment_method_enum, nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("reference_number", sa.String(length=128), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_payment_records_id"), "payment_records", ["id"], unique=False)
    op.create_index(op.f("ix_payment_records_order_id"), "payment_records", ["order_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_payment_records_order_id"), table_name="payment_records")
    op.drop_index(op.f("ix_payment_records_id"), table_name="payment_records")
    op.drop_table("payment_records")

    bind = op.get_bind()
    payment_method_enum.drop(bind, checkfirst=True)
