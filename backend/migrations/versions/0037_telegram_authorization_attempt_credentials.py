"""Persist Telegram authorization request state across API workers."""

from alembic import op
import sqlalchemy as sa


revision = "0037_telegram_authorization_attempt_credentials"
down_revision = "0036_scout_telegram_reporting"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("telegram_authorization_attempts")}
    if "phone" not in columns:
        op.add_column("telegram_authorization_attempts", sa.Column("phone", sa.String(40), nullable=True))
    if "phone_code_hash" not in columns:
        op.add_column("telegram_authorization_attempts", sa.Column("phone_code_hash", sa.String(255), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("telegram_authorization_attempts")}
    if "phone_code_hash" in columns:
        op.drop_column("telegram_authorization_attempts", "phone_code_hash")
    if "phone" in columns:
        op.drop_column("telegram_authorization_attempts", "phone")
