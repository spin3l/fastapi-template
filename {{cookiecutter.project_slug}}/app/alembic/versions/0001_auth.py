"""Users, their resource grants{% if cookiecutter.__password %} and failed sign-in attempts{% endif %}

Revision ID: 0001
Revises:
Create Date: 2026-12-12 00:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=64), nullable=False),
{% if cookiecutter.__password %}
        sa.Column("hashed_password", sa.String(length=255), nullable=True),
{% endif %}
{% if cookiecutter.__google %}
        sa.Column("google_subject", sa.String(length=255), nullable=True),
{% endif %}
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("role", sa.String(length=20), server_default="user", nullable=False),
        sa.Column("token_version", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
{% if cookiecutter.__google %}
        sa.UniqueConstraint("google_subject"),
{% endif %}
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)

    op.create_table(
        "resource_grants",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=255), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "resource_type", "resource_id"),
    )
{% if cookiecutter.__password %}

    op.create_table(
        "auth_attempts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(length=320), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_auth_attempts_key"), "auth_attempts", ["key"])
    op.create_index(op.f("ix_auth_attempts_at"), "auth_attempts", ["at"])
{% endif %}


def downgrade() -> None:
{% if cookiecutter.__password %}
    op.drop_index(op.f("ix_auth_attempts_at"), table_name="auth_attempts")
    op.drop_index(op.f("ix_auth_attempts_key"), table_name="auth_attempts")
    op.drop_table("auth_attempts")
{% endif %}
    op.drop_table("resource_grants")
    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")
