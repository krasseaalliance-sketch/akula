"""Backfill scope on existing ASmeT message and entity projections."""

from alembic import op
import sqlalchemy as sa


revision = "0070_constructive_asmet_space_scope"
down_revision = "0069_constructive_object_documents"
branch_labels = None
depends_on = None


_TABLES = (
    "constructive_asmet_messages",
    "constructive_detected_entities",
    "constructive_detected_entity_evidence",
)


def _count(bind: sa.Connection, statement: str) -> int:
    return int(bind.execute(sa.text(statement)).scalar_one())


def upgrade() -> None:
    bind = op.get_bind()

    for table_name in _TABLES:
        conflicts = _count(
            bind,
            f"""SELECT COUNT(*) FROM {table_name} AS scoped
                JOIN constructive_organizations AS org
                  ON org.id = scoped.organization_id
                WHERE scoped.space_id IS NOT NULL
                  AND org.space_id IS NOT NULL
                  AND scoped.space_id <> org.space_id""",
        )
        if conflicts:
            raise RuntimeError("CONSTRUCTIVE_ASMET_SPACE_SCOPE_CONFLICT")

    evidence_conflicts = _count(
        bind,
        """SELECT COUNT(*)
           FROM constructive_detected_entity_evidence AS evidence
           JOIN constructive_detected_entities AS entity
             ON entity.id = evidence.entity_id
           WHERE evidence.organization_id <> entity.organization_id
              OR (evidence.space_id IS NOT NULL AND entity.space_id IS NOT NULL
                  AND evidence.space_id <> entity.space_id)""",
    )
    if evidence_conflicts:
        raise RuntimeError("CONSTRUCTIVE_ASMET_SPACE_SCOPE_CONFLICT")

    # Only fill absent values from the directly owning organization. Preserve
    # all populated values and leave organizations without a space unresolved.
    for table_name in _TABLES:
        bind.execute(
            sa.text(
                f"""UPDATE {table_name} AS scoped
                    SET space_id = (
                        SELECT org.space_id FROM constructive_organizations AS org
                        WHERE org.id = scoped.organization_id
                    )
                    WHERE scoped.space_id IS NULL
                      AND scoped.organization_id IS NOT NULL
                      AND EXISTS (
                        SELECT 1 FROM constructive_organizations AS org
                        WHERE org.id = scoped.organization_id
                          AND org.space_id IS NOT NULL
                      )"""
            )
        )


def downgrade() -> None:
    # Scope values are recoverable ownership data; clearing them would re-open
    # the original cross-space visibility and processing gap.
    pass
