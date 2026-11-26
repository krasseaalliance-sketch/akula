"""Add workspace-scoped Core memory, decisions and skill contracts."""

import sqlalchemy as sa
from alembic import op


revision = "0075_core_business_governance"
down_revision = "0074_constructive_object_documents"
branch_labels = None
depends_on = None


def _index(table: str, column: str) -> None:
    op.create_index(f"ix_{table}_{column}", table, [column])


def upgrade() -> None:
    op.create_table(
        "core_memory",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("memory_key", sa.String(120), nullable=False),
        sa.Column("scope_type", sa.String(20), nullable=False),
        sa.Column("scope_id", sa.String(36), nullable=True),
        sa.Column("memory_type", sa.String(40), nullable=False),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("source_type", sa.String(40), nullable=False, server_default="CREATOR"),
        sa.Column("source_ref", sa.String(1000), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("supersedes_id", sa.String(36), sa.ForeignKey("core_memory.id"), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="ACTIVE"),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("workspace_id", "memory_key", "version", name="uq_core_memory_version"),
        sa.CheckConstraint("scope_type IN ('BUSINESS', 'PRODUCT', 'PROJECT', 'TASK')", name="ck_core_memory_scope"),
        sa.CheckConstraint("memory_type IN ('OWNER_PROFILE', 'BUSINESS_CONTEXT', 'PROJECT_CONTEXT', 'SESSION_SUMMARY', 'REFERENCE')", name="ck_core_memory_type"),
        sa.CheckConstraint("status IN ('ACTIVE', 'ARCHIVED')", name="ck_core_memory_status"),
    )
    for column in ("workspace_id", "memory_key", "scope_id", "created_at"):
        _index("core_memory", column)

    op.create_table(
        "core_decisions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("product_id", sa.String(36), sa.ForeignKey("core_products.id"), nullable=True),
        sa.Column("project_id", sa.String(36), sa.ForeignKey("core_projects.id"), nullable=True),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("decision", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("alternatives", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="DRAFT"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("supersedes_id", sa.String(36), sa.ForeignKey("core_decisions.id"), nullable=True),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("decided_by", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("status IN ('DRAFT', 'APPROVED', 'REJECTED', 'SUPERSEDED')", name="ck_core_decisions_status"),
    )
    for column in ("workspace_id", "product_id", "project_id", "created_at", "updated_at"):
        _index("core_decisions", column)

    op.create_table(
        "core_skills",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("skill_key", sa.String(120), nullable=False),
        sa.Column("name", sa.String(240), nullable=False),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column("inputs", sa.JSON(), nullable=False),
        sa.Column("procedure", sa.JSON(), nullable=False),
        sa.Column("prohibitions", sa.JSON(), nullable=False),
        sa.Column("outputs", sa.JSON(), nullable=False),
        sa.Column("verification_criteria", sa.JSON(), nullable=False),
        sa.Column("source_ref", sa.String(1000), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("supersedes_id", sa.String(36), sa.ForeignKey("core_skills.id"), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="DRAFT"),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("verified_by", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("verified_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("workspace_id", "skill_key", "version", name="uq_core_skills_version"),
        sa.CheckConstraint("status IN ('DRAFT', 'VERIFIED', 'DEPRECATED')", name="ck_core_skills_status"),
    )
    for column in ("workspace_id", "skill_key", "created_at", "updated_at"):
        _index("core_skills", column)


def downgrade() -> None:
    raise NotImplementedError("Core governance records are append-oriented and must not be downgraded destructively")
