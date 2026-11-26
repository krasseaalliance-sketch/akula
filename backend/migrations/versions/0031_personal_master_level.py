"""Move Master level marker from cabinet membership to the user contact."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "0031_personal_master_level"
down_revision = "0030_constructive_master_level"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = inspect(op.get_bind())
    user_columns = {column["name"] for column in inspector.get_columns("users")}
    if "master_level" not in user_columns:
        op.add_column("users", sa.Column("master_level", sa.Integer(), nullable=True))
    op.execute(
        sa.text(
            """
            UPDATE users
            SET master_level = (
                SELECT MAX(master_level)
                FROM constructive_cabinets
                WHERE constructive_cabinets.user_id = users.id
                  AND constructive_cabinets.role = 'MASTER'
                  AND constructive_cabinets.master_level IS NOT NULL
            )
            WHERE EXISTS (
                SELECT 1
                FROM constructive_cabinets
                WHERE constructive_cabinets.user_id = users.id
                  AND constructive_cabinets.role = 'MASTER'
                  AND constructive_cabinets.master_level IS NOT NULL
            )
            """
        )
    )
    cabinet_columns = {column["name"] for column in inspect(op.get_bind()).get_columns("constructive_cabinets")}
    if "master_level" in cabinet_columns:
        op.drop_column("constructive_cabinets", "master_level")


def downgrade() -> None:
    op.add_column(
        "constructive_cabinets",
        sa.Column("master_level", sa.Integer(), nullable=True),
    )
    op.execute(
        sa.text(
            """
            UPDATE constructive_cabinets
            SET master_level = (
                SELECT users.master_level
                FROM users
                WHERE users.id = constructive_cabinets.user_id
            )
            WHERE role = 'MASTER'
            """
        )
    )
    op.drop_column("users", "master_level")
