"""Create encrypted, versioned documents for Constructive objects."""
import sqlalchemy as sa
from alembic import op

revision = "0074_constructive_object_documents"
down_revision = "0073_merge_event_and_yacht_heads"
branch_labels = None
depends_on = None

def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if inspector.has_table("constructive_object_documents"):
        return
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
    op.create_index("ix_constructive_object_documents_archived_at", "constructive_object_documents", ["archived_at"])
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
        sa.UniqueConstraint("document_id", "version_number", name="uq_constructive_object_document_version"),
    )
    op.create_index("ix_constructive_object_document_versions_document_id", "constructive_object_document_versions", ["document_id"])

def downgrade() -> None:
    # Revision 0069 owns these tables and its downgrade checks for retained data.
    # Removing them here would corrupt the schema expected by revision 0073.
    pass
