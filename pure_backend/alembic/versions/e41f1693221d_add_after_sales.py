"""add after sales

Revision ID: e41f1693221d
Revises: c8a7f03de213
Create Date: 2026-03-24 17:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "e41f1693221d"
down_revision: Union[str, None] = "c8a7f03de213"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


after_sales_type_enum = sa.Enum("return", "exchange", name="after_sales_type", native_enum=False)
after_sales_status_enum = sa.Enum(
    "pending",
    "approved",
    "completed",
    "rejected",
    name="after_sales_status",
    native_enum=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    after_sales_type_enum.create(bind, checkfirst=True)
    after_sales_status_enum.create(bind, checkfirst=True)

    op.create_table(
        "after_sales_orders",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("original_order_id", sa.Integer(), nullable=False),
        sa.Column("type", after_sales_type_enum, nullable=False),
        sa.Column("status", after_sales_status_enum, nullable=False, server_default="pending"),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("refund_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["original_order_id"], ["orders.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_after_sales_orders_id"), "after_sales_orders", ["id"], unique=False)
    op.create_index(
        op.f("ix_after_sales_orders_original_order_id"), "after_sales_orders", ["original_order_id"], unique=False
    )
    op.create_index(op.f("ix_after_sales_orders_idempotency_key"), "after_sales_orders", ["idempotency_key"], unique=True)

    op.create_table(
        "after_sales_lines",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("after_sales_order_id", sa.Integer(), nullable=False),
        sa.Column("original_order_line_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_refund_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.ForeignKeyConstraint(["after_sales_order_id"], ["after_sales_orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["original_order_line_id"], ["order_lines.id"]),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_after_sales_lines_id"), "after_sales_lines", ["id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_after_sales_lines_id"), table_name="after_sales_lines")
    op.drop_table("after_sales_lines")

    op.drop_index(op.f("ix_after_sales_orders_idempotency_key"), table_name="after_sales_orders")
    op.drop_index(op.f("ix_after_sales_orders_original_order_id"), table_name="after_sales_orders")
    op.drop_index(op.f("ix_after_sales_orders_id"), table_name="after_sales_orders")
    op.drop_table("after_sales_orders")

    bind = op.get_bind()
    after_sales_status_enum.drop(bind, checkfirst=True)
    after_sales_type_enum.drop(bind, checkfirst=True)
