"""Allow RAW_HISTORY checkpoints in Telegram sync cursors."""

from alembic import op
from sqlalchemy import inspect, text


revision = "0064_telegram_cursor_raw_history"
down_revision = "0063_telegram_raw_history_batches"
branch_labels = None
depends_on = None


def upgrade() -> None:
    _replace_sync_type_check(
        "sync_type IN ('DIALOGS', 'RULES', 'MESSAGES', 'INCOMING', 'HEALTH', 'RAW_HISTORY')"
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.execute(text("SELECT 1 FROM telegram_sync_cursors WHERE sync_type = 'RAW_HISTORY' LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while RAW_HISTORY checkpoints exist")
    _replace_sync_type_check("sync_type IN ('DIALOGS', 'RULES', 'MESSAGES', 'INCOMING', 'HEALTH')")


def _replace_sync_type_check(expression: str) -> None:
    bind = op.get_bind()
    existing = {
        constraint["name"]
        for constraint in inspect(bind).get_check_constraints("telegram_sync_cursors")
        if constraint.get("name")
    }
    with op.batch_alter_table("telegram_sync_cursors") as batch:
        if "ck_telegram_cursors_type" in existing:
            batch.drop_constraint("ck_telegram_cursors_type", type_="check")
        batch.create_check_constraint("ck_telegram_cursors_type", expression)
