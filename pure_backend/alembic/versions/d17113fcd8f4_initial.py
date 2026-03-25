"""initial

Revision ID: d17113fcd8f4
Revises:
Create Date: 2026-03-24 13:46:00.000000

"""
from typing import Sequence, Union

import alembic.op as op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "d17113fcd8f4"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


role_enum = sa.Enum(
    "admin",
    "store_manager",
    "cashier",
    "project_applicant",
    "reviewer",
    name="user_role",
    native_enum=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    role_enum.create(bind, checkfirst=True)
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=100), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("role", role_enum, nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_locked", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "failed_login_attempts",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_users_id"), "users", ["id"], unique=False)
    op.create_index(op.f("ix_users_username"), "users", ["username"], unique=True)

    op.execute(
        sa.text(
            """
            INSERT INTO users (
                username,
                hashed_password,
                role,
                is_active,
                is_locked,
                failed_login_attempts,
                locked_until
            )
            SELECT
                :username,
                :hashed_password,
                :role,
                true,
                false,
                0,
                NULL
            WHERE NOT EXISTS (
                SELECT 1 FROM users WHERE username = :username
            )
            """
        ).bindparams(
            username="admin",
            hashed_password="$2b$12$59/U07z94YOpegBXR/5kJO9yKZoTGJOBYw6s4K08OvDbkMDXfiCj6",
            role="admin",
        )
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_users_username"), table_name="users")
    op.drop_index(op.f("ix_users_id"), table_name="users")
    op.drop_table("users")
    bind = op.get_bind()
    role_enum.drop(bind, checkfirst=True)
