"""Add one-time password setup tokens."""

from alembic import op
import sqlalchemy as sa


revision = "0028_user_password_setup_tokens"
down_revision = "0027_user_recovery_contacts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user_password_setup_tokens",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("token_hash", sa.String(128), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("used_at", sa.DateTime()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("token_hash", name="uq_user_password_setup_token_hash"),
    )
    op.create_index("ix_user_password_setup_tokens_user_id", "user_password_setup_tokens", ["user_id"])
    op.create_index("ix_user_password_setup_tokens_token_hash", "user_password_setup_tokens", ["token_hash"])


def downgrade() -> None:
    op.drop_index("ix_user_password_setup_tokens_token_hash", table_name="user_password_setup_tokens")
    op.drop_index("ix_user_password_setup_tokens_user_id", table_name="user_password_setup_tokens")
    op.drop_table("user_password_setup_tokens")
