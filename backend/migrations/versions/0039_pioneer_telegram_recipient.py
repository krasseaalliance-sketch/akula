"""Store each Pioneer's Telegram recipient for reports."""

from alembic import op
import sqlalchemy as sa


revision = "0039_pioneer_telegram_recipient"
down_revision = "0038_telegram_authorization_pending_session"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("users")}
    if "telegram_recipient" not in columns:
        op.add_column("users", sa.Column("telegram_recipient", sa.String(160), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("users")}
    if "telegram_recipient" in columns:
        op.drop_column("users", "telegram_recipient")
