"""add notifications

Revision ID: 9df16b36c90b
Revises: f2a93c751cb6
Create Date: 2026-03-24 18:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "9df16b36c90b"
down_revision: Union[str, None] = "f2a93c751cb6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


notification_event_type_enum = sa.Enum(
    "pending_approval",
    "contract_expiration",
    "budget_alert",
    name="notification_event_type",
    native_enum=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    notification_event_type_enum.create(bind, checkfirst=True)

    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("recipient_id", sa.Integer(), nullable=False),
        sa.Column("event_type", notification_event_type_enum, nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("related_object_type", sa.String(length=100), nullable=False),
        sa.Column("related_object_id", sa.Integer(), nullable=False),
        sa.Column("is_delivered", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["recipient_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_notifications_id"), "notifications", ["id"], unique=False)
    op.create_index(op.f("ix_notifications_recipient_id"), "notifications", ["recipient_id"], unique=False)

    op.create_table(
        "notification_frequency_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("recipient_id", sa.Integer(), nullable=False),
        sa.Column("event_type", notification_event_type_enum, nullable=False),
        sa.Column("object_id", sa.Integer(), nullable=False),
        sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["recipient_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_notification_frequency_logs_id"), "notification_frequency_logs", ["id"], unique=False)
    op.create_index(
        op.f("ix_notification_frequency_logs_recipient_id"),
        "notification_frequency_logs",
        ["recipient_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_notification_frequency_logs_recipient_id"), table_name="notification_frequency_logs")
    op.drop_index(op.f("ix_notification_frequency_logs_id"), table_name="notification_frequency_logs")
    op.drop_table("notification_frequency_logs")

    op.drop_index(op.f("ix_notifications_recipient_id"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_id"), table_name="notifications")
    op.drop_table("notifications")

    bind = op.get_bind()
    notification_event_type_enum.drop(bind, checkfirst=True)
