"""Persist the encrypted Telegram authorization session between code requests."""

from alembic import op
import sqlalchemy as sa


revision = "0038_telegram_authorization_pending_session"
down_revision = "0037_telegram_authorization_attempt_credentials"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("telegram_authorization_attempts")}
    if "session_reference" not in columns:
        op.add_column("telegram_authorization_attempts", sa.Column("session_reference", sa.String(500), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("telegram_authorization_attempts")}
    if "session_reference" in columns:
        op.drop_column("telegram_authorization_attempts", "session_reference")
