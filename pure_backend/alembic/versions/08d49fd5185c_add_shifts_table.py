"""add_shifts_table

Revision ID: 08d49fd5185c
Revises: b8f9d6a1c3e4
Create Date: 2026-03-26 10:25:08.659500

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "08d49fd5185c"
down_revision: Union[str, None] = "b8f9d6a1c3e4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


shift_status_enum = sa.Enum(
    "scheduled",
    "checked_in",
    "checked_out",
    "cancelled",
    name="shift_status",
    native_enum=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    shift_status_enum.create(bind, checkfirst=True)

    op.create_table(
        "shifts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("shift_date", sa.Date(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("status", shift_status_enum, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_shifts_id"), "shifts", ["id"], unique=False)
    op.create_index(op.f("ix_shifts_user_id"), "shifts", ["user_id"], unique=False)
    op.create_index(op.f("ix_shifts_shift_date"), "shifts", ["shift_date"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_shifts_shift_date"), table_name="shifts")
    op.drop_index(op.f("ix_shifts_user_id"), table_name="shifts")
    op.drop_index(op.f("ix_shifts_id"), table_name="shifts")
    op.drop_table("shifts")

    bind = op.get_bind()
    shift_status_enum.drop(bind, checkfirst=True)
