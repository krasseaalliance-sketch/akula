"""Keep work-hour niche separate from its parent object."""

from alembic import op
import sqlalchemy as sa

revision = "0065_constructive_work_hour_niche"
down_revision = "0064_telegram_cursor_raw_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("constructive_work_hour_entries", sa.Column("niche_name", sa.String(length=160), nullable=True))
    op.create_index("ix_constructive_work_hour_entries_niche_name", "constructive_work_hour_entries", ["niche_name"])


def downgrade() -> None:
    op.drop_index("ix_constructive_work_hour_entries_niche_name", table_name="constructive_work_hour_entries")
    op.drop_column("constructive_work_hour_entries", "niche_name")
