"""Add a shared Constructive space while retaining legacy org columns temporarily."""

from collections import defaultdict
from uuid import uuid4

from alembic import op
import sqlalchemy as sa


revision = "0049_constructive_unbound_space"
down_revision = "0048_constructive_integrations"
branch_labels = None
depends_on = None


OPERATIONAL_TABLES = (
    "constructive_objects",
    "constructive_object_assignments",
    "constructive_employees",
    "constructive_warehouses",
    "constructive_rates",
    "constructive_ledger_rows",
    "constructive_cabinets",
    "constructive_cabinet_invites",
    "constructive_max_link_challenges",
    "constructive_max_bindings",
    "constructive_asmet_messages",
    "constructive_detected_entities",
    "constructive_detected_entity_evidence",
)


def _space_foreign_key_name(table_name: str) -> str:
    # Keep below PostgreSQL's 63-byte identifier limit.
    return f"fk_space_{table_name}"


def upgrade() -> None:
    op.create_table(
        "constructive_spaces",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="ACTIVE"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("owner_id", name="uq_constructive_space_owner"),
    )
    op.create_index("ix_constructive_spaces_owner_id", "constructive_spaces", ["owner_id"], unique=True)
    op.create_table(
        "constructive_space_members",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("space_id", sa.String(36), sa.ForeignKey("constructive_spaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="ACTIVE"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("space_id", "user_id", name="uq_constructive_space_member"),
    )
    op.create_index("ix_constructive_space_members_space_id", "constructive_space_members", ["space_id"])
    op.create_index("ix_constructive_space_members_user_id", "constructive_space_members", ["user_id"])

    bind = op.get_bind()
    organization_rows = bind.execute(sa.text(
        "SELECT o.id, w.owner_id FROM constructive_organizations o "
        "LEFT JOIN workspaces w ON w.id = o.workspace_id ORDER BY o.id"
    )).mappings().all()
    creator_rows = bind.execute(sa.text(
        "SELECT organization_id, user_id FROM constructive_cabinets "
        "WHERE role = 'CREATOR' AND status = 'ACTIVE' ORDER BY organization_id, user_id"
    )).all()
    creators_by_org: dict[str, list[str]] = defaultdict(list)
    for organization_id, user_id in creator_rows:
        creators_by_org[organization_id].append(user_id)

    owner_by_org: dict[str, str] = {}
    for row in organization_rows:
        creators = creators_by_org.get(row.id, [])
        # Constructive organizations share the workspace owned by the account
        # owner. Legacy cabinet rows can contain duplicate Creator assignments;
        # they must not split a shared Constructive space or bind the workspace
        # to one of those organization-level rows.
        owner_id = row.owner_id or (creators[0] if len(creators) == 1 else None)
        if not owner_id:
            raise RuntimeError(f"Cannot find owner for Constructive organization {row.id}")
        owner_by_org[row.id] = owner_id

    owners = sorted(set(owner_by_org.values()))
    space_by_owner: dict[str, str] = {}
    for owner_id in owners:
        space_id = str(uuid4())
        space_by_owner[owner_id] = space_id
        bind.execute(sa.text(
            "INSERT INTO constructive_spaces (id, owner_id, status, created_at, updated_at) "
            "VALUES (:id, :owner_id, 'ACTIVE', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        ), {"id": space_id, "owner_id": owner_id})
        bind.execute(sa.text(
            "INSERT INTO constructive_space_members (id, space_id, user_id, role, status, created_at, updated_at) "
            "VALUES (:id, :space_id, :user_id, 'CREATOR', 'ACTIVE', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        ), {"id": str(uuid4()), "space_id": space_id, "user_id": owner_id})

    space_by_org = {org_id: space_by_owner[owner_id] for org_id, owner_id in owner_by_org.items()}
    tables = ["constructive_organizations", *OPERATIONAL_TABLES]
    for table_name in tables:
        with op.batch_alter_table(table_name) as batch:
            batch.add_column(sa.Column("space_id", sa.String(36), nullable=True))
            batch.create_foreign_key(
                _space_foreign_key_name(table_name),
                "constructive_spaces",
                ["space_id"],
                ["id"],
                ondelete="CASCADE",
            )
        op.create_index(f"ix_{table_name}_space_id", table_name, ["space_id"])

    org_table = sa.table(
        "constructive_organizations",
        sa.column("id", sa.String(36)),
        sa.column("space_id", sa.String(36)),
    )
    for organization_id, space_id in space_by_org.items():
        bind.execute(org_table.update().where(org_table.c.id == organization_id).values(space_id=space_id))

    for table_name in OPERATIONAL_TABLES:
        connection = sa.table(table_name, sa.column("organization_id", sa.String(36)), sa.column("space_id", sa.String(36)))
        for organization_id, space_id in space_by_org.items():
            bind.execute(connection.update().where(connection.c.organization_id == organization_id).values(space_id=space_id))

        missing = bind.execute(sa.text(f"SELECT COUNT(*) FROM {table_name} WHERE space_id IS NULL")).scalar_one()
        if missing:
            if len(space_by_owner) != 1:
                raise RuntimeError(f"Cannot assign {missing} unscoped rows in {table_name} to one Constructive space")
            only_space_id = next(iter(space_by_owner.values()))
            bind.execute(connection.update().where(connection.c.space_id.is_(None)).values(space_id=only_space_id))

    memberships: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    cabinet_rows = bind.execute(sa.text(
        "SELECT c.organization_id, c.user_id, c.role, c.status "
        "FROM constructive_cabinets c ORDER BY c.organization_id, c.user_id"
    )).all()
    for organization_id, user_id, role, status in cabinet_rows:
        owner_id = owner_by_org.get(organization_id)
        if owner_id is None:
            raise RuntimeError(f"Cabinet membership refers to unknown organization {organization_id}")
        space_id = space_by_owner[owner_id]
        if user_id == owner_id:
            continue
        memberships[(space_id, user_id)].append((role, status))

    priority = {"WORKER": 0, "BRIGADIER": 1, "MASTER": 2, "CREATOR": 3}
    for (space_id, user_id), entries in memberships.items():
        active_roles = [role for role, status in entries if status == "ACTIVE"]
        roles = active_roles or [role for role, _ in entries]
        role = min(roles, key=lambda value: priority.get(value, -1))
        status = "ACTIVE" if active_roles else "INACTIVE"
        bind.execute(sa.text(
            "INSERT INTO constructive_space_members (id, space_id, user_id, role, status, created_at, updated_at) "
            "VALUES (:id, :space_id, :user_id, :role, :status, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        ), {"id": str(uuid4()), "space_id": space_id, "user_id": user_id, "role": role, "status": status})


def downgrade() -> None:
    bind = op.get_bind()
    if bind.execute(sa.text("SELECT 1 FROM constructive_spaces LIMIT 1")).first() is not None:
        raise RuntimeError("Cannot downgrade Constructive spaces while existing data depends on them")
    for table_name in reversed(["constructive_organizations", *OPERATIONAL_TABLES]):
        op.drop_index(f"ix_{table_name}_space_id", table_name=table_name)
        with op.batch_alter_table(table_name) as batch:
            batch.drop_constraint(_space_foreign_key_name(table_name), type_="foreignkey")
            batch.drop_column("space_id")
    op.drop_index("ix_constructive_space_members_user_id", table_name="constructive_space_members")
    op.drop_index("ix_constructive_space_members_space_id", table_name="constructive_space_members")
    op.drop_table("constructive_space_members")
    op.drop_index("ix_constructive_spaces_owner_id", table_name="constructive_spaces")
    op.drop_table("constructive_spaces")
