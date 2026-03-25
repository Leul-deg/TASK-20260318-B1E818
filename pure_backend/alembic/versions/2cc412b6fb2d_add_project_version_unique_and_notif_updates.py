"""add project version unique and notification updates

Revision ID: 2cc412b6fb2d
Revises: 8edabcc189f2
Create Date: 2026-03-25 08:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "2cc412b6fb2d"
down_revision: Union[str, None] = "8edabcc189f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_project_version_number",
        "project_versions",
        ["project_id", "version_number"],
    )

    op.execute(
        sa.text(
            """
            UPDATE notifications
            SET event_type = 'review_completed'
            WHERE event_type = 'pending_approval'
              AND title = 'Project Review Update'
            """
        )
    )

    op.execute(
        sa.text(
            """
            UPDATE notification_frequency_logs
            SET event_type = 'review_completed'
            WHERE event_type = 'pending_approval'
            """
        )
    )

    op.create_unique_constraint(
        "uq_notification_frequency",
        "notification_frequency_logs",
        ["recipient_id", "event_type", "object_id"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_notification_frequency", "notification_frequency_logs", type_="unique")
    op.drop_constraint("uq_project_version_number", "project_versions", type_="unique")
