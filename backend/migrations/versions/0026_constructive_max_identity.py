"""Bind MAX sender identities to Constructive users and messages."""

import sqlalchemy as sa
from alembic import op

revision = "0026_constructive_max_identity"
down_revision = "0025_core_day4_production_evidence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    user_columns = {column["name"] for column in inspector.get_columns("users")}
    if "max_user_id" not in user_columns:
        op.add_column("users", sa.Column("max_user_id", sa.String(200), nullable=True))
    user_indexes = {index["name"] for index in inspector.get_indexes("users")}
    if "ix_users_max_user_id" not in user_indexes:
        op.create_index("ix_users_max_user_id", "users", ["max_user_id"], unique=True)

    message_columns = {column["name"] for column in inspector.get_columns("constructive_asmet_messages")}
    if "sender_user_id" not in message_columns:
        with op.batch_alter_table("constructive_asmet_messages") as batch_op:
            batch_op.add_column(
                sa.Column(
                    "sender_user_id",
                    sa.String(36),
                    sa.ForeignKey("users.id", name="fk_constructive_asmet_messages_sender_user_id_users"),
                    nullable=True,
                )
            )
    message_indexes = {index["name"] for index in inspector.get_indexes("constructive_asmet_messages")}
    if "ix_constructive_asmet_messages_sender_user_id" not in message_indexes:
        op.create_index(
            "ix_constructive_asmet_messages_sender_user_id",
            "constructive_asmet_messages",
            ["sender_user_id"],
        )


def downgrade() -> None:
    op.drop_index("ix_constructive_asmet_messages_sender_user_id", table_name="constructive_asmet_messages")
    with op.batch_alter_table("constructive_asmet_messages") as batch_op:
        batch_op.drop_column("sender_user_id")
    op.drop_index("ix_users_max_user_id", table_name="users")
    op.drop_column("users", "max_user_id")
