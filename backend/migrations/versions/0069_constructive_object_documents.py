"""Store encrypted, versioned documents on Constructive objects."""

import sqlalchemy as sa
from alembic import op

revision = "0069_constructive_object_documents"
down_revision = "0068_constructive_max_identity_backfill"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "constructive_object_documents",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("object_id", sa.String(36), sa.ForeignKey("constructive_objects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("constructive_organizations.id", ondelete="CASCADE"), nullable=True),
        sa.Column("space_id", sa.String(36), sa.ForeignKey("constructive_spaces.id", ondelete="CASCADE"), nullable=True),
        sa.Column("display_name", sa.String(200), nullable=False),
        sa.Column("category", sa.String(80), nullable=True),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("archived_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_constructive_object_documents_object_id", "constructive_object_documents", ["object_id"])
    op.create_index("ix_constructive_object_documents_organization_id", "constructive_object_documents", ["organization_id"])
    op.create_index("ix_constructive_object_documents_space_id", "constructive_object_documents", ["space_id"])
    op.create_index("ix_constructive_object_documents_archived_at", "constructive_object_documents", ["archived_at"])
    op.create_index("ix_constructive_object_documents_object_archive", "constructive_object_documents", ["object_id", "archived_at"])

    op.create_table(
        "constructive_object_document_versions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("document_id", sa.String(36), sa.ForeignKey("constructive_object_documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("storage_key", sa.String(80), nullable=False, unique=True),
        sa.Column("original_filename", sa.String(240), nullable=False),
        sa.Column("content_type", sa.String(120), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("plaintext_sha256", sa.String(64), nullable=False),
        sa.Column("encryption_key_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("encrypted_data_key", sa.LargeBinary(), nullable=False),
        sa.Column("wrapping_nonce", sa.LargeBinary(), nullable=False),
        sa.Column("data_nonce", sa.LargeBinary(), nullable=False),
        sa.Column("note", sa.String(1000), nullable=True),
        sa.Column("uploaded_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("version_number >= 1", name="ck_constructive_object_document_version_positive"),
        sa.CheckConstraint("byte_size > 0 AND byte_size <= 67108864", name="ck_constructive_object_document_version_size"),
        sa.UniqueConstraint("document_id", "version_number", name="uq_constructive_object_document_version"),
    )
    op.create_index("ix_constructive_object_document_versions_document_id", "constructive_object_document_versions", ["document_id"])
    op.create_index("ix_constructive_object_document_versions_document", "constructive_object_document_versions", ["document_id", "version_number"])


def downgrade() -> None:
    bind = op.get_bind()
    document_count = bind.execute(sa.text("SELECT COUNT(*) FROM constructive_object_documents")).scalar_one()
    version_count = bind.execute(sa.text("SELECT COUNT(*) FROM constructive_object_document_versions")).scalar_one()
    if document_count or version_count:
        raise RuntimeError("CONSTRUCTIVE_OBJECT_DOCUMENTS_NOT_EMPTY")
    op.drop_index("ix_constructive_object_document_versions_document", table_name="constructive_object_document_versions")
    op.drop_index("ix_constructive_object_document_versions_document_id", table_name="constructive_object_document_versions")
    op.drop_table("constructive_object_document_versions")
    op.drop_index("ix_constructive_object_documents_object_archive", table_name="constructive_object_documents")
    op.drop_index("ix_constructive_object_documents_archived_at", table_name="constructive_object_documents")
    op.drop_index("ix_constructive_object_documents_space_id", table_name="constructive_object_documents")
    op.drop_index("ix_constructive_object_documents_organization_id", table_name="constructive_object_documents")
    op.drop_index("ix_constructive_object_documents_object_id", table_name="constructive_object_documents")
    op.drop_table("constructive_object_documents")
