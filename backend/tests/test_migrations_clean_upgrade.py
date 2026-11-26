import os
import runpy
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest
import sqlalchemy as sa
from app.constructive_access import resolve_constructive_sender
from app.models import (
    AuditEvent,
    ConstructiveMaxBinding,
    ConstructiveObject,
    ConstructiveOrganization,
    User,
    Workspace,
)
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session


def _run_alembic(root: Path, backend: Path, database_url: str, *arguments: str) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    environment.update({"DATABASE_URL": database_url, "PYTHONPATH": str(backend)})
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", str(root / "alembic.ini"), *arguments],
        cwd=root,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )


def test_telegram_engine_migration_registers_future_fk_target_for_fresh_postgres():
    backend = Path(__file__).resolve().parents[1]
    migration = runpy.run_path(str(backend / "migrations" / "versions" / "0003_telegram_engine.py"))

    assert "telegram_sync_batches" in migration["NEW_TABLES"]


def test_fresh_sqlite_database_upgrades_to_alembic_head(tmp_path: Path):
    root = Path(__file__).resolve().parents[2]
    backend = root / "backend"
    database = tmp_path / "fresh.sqlite3"
    database_url = f"sqlite:///{database.as_posix()}"

    previous = _run_alembic(root, backend, database_url, "upgrade", "0056_constructive_asmet_safe_replay")
    assert previous.returncode == 0, previous.stdout + previous.stderr

    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO product_opportunities "
            "(id,organization_id,company_id,campaign_id,dedupe_key,title,summary,need,appeared_at,why_matches,status,created_at,updated_at) "
            "VALUES ('legacy-opportunity','org','company','campaign','legacy-key','Legacy','Summary','Need','2026-10-04','Match','NEW','2026-10-04','2026-10-04')"
        )
    engine.dispose()

    result = _run_alembic(root, backend, database_url, "upgrade", "head")

    assert result.returncode == 0, result.stdout + result.stderr
    current = _run_alembic(root, backend, database_url, "current")
    assert current.returncode == 0, current.stdout + current.stderr
    assert "0083_core_vision_memory (head)" in current.stdout

    engine = create_engine(database_url)
    try:
        columns = {column["name"] for column in inspect(engine).get_columns("leads")}
        assert "source_message_id" in columns
        inspector = inspect(engine)
        assert "constructive_max_link_challenges" in inspector.get_table_names()
        assert {"core_clients", "core_client_instructions"} <= set(inspector.get_table_names())
        client_columns = {column["name"] for column in inspector.get_columns("core_clients")}
        assert {"client_key", "tariff_name", "tariff_amount_minor", "card_limit", "payment_status", "payment_recorded_by"} <= client_columns
        bridge_columns = {column["name"] for column in inspector.get_columns("constructive_bank_bridge_instances")}
        assert "client_id" in bridge_columns
        assert {"constructive_asmet_replay_batches", "constructive_asmet_processing_attempts", "constructive_asmet_replay_discrepancies"} <= set(inspector.get_table_names())
        assert "constructive_max_bindings" in inspector.get_table_names()
        payment_columns = {column["name"] for column in inspector.get_columns("constructive_employee_payments")}
        assert {
            "payment_method", "source_file", "source_file_sha256", "source_sheet", "source_row",
            "original_employee_name", "source_object_name", "import_batch_id",
        } <= payment_columns
        assert "constructive_employee_payment_import_batches" in inspector.get_table_names()
        assert "constructive_employee_payment_import_reviews" in inspector.get_table_names()
        assert "niche_name" in {column["name"] for column in inspector.get_columns("constructive_work_hour_entries")}
        assert {"constructive_spaces", "constructive_space_members"} <= set(inspector.get_table_names())
        assert "space_id" in {column["name"] for column in inspector.get_columns("constructive_objects")}
        object_columns = {column["name"] for column in inspector.get_columns("constructive_objects")}
        assert {"latitude", "longitude"} <= object_columns
        invite_columns = {column["name"]: column for column in inspector.get_columns("constructive_cabinet_invites")}
        asmet_message_columns = {column["name"]: column for column in inspector.get_columns("constructive_asmet_messages")}
        opportunity_columns = {column["name"]: column for column in inspector.get_columns("product_opportunities")}
        assert {"track", "evidence_json", "enrichment_json"} <= set(opportunity_columns)
        assert opportunity_columns["track"]["default"] == "'ACTIVE_DEMAND'"
        with engine.connect() as connection:
            legacy = connection.exec_driver_sql(
                "SELECT track, evidence_json, enrichment_json FROM product_opportunities WHERE id='legacy-opportunity'"
            ).one()
        assert legacy.track == "ACTIVE_DEMAND"
        assert legacy.evidence_json == "{}"
        assert legacy.enrichment_json == "{}"
        assert invite_columns["organization_id"]["nullable"] is True
        assert invite_columns["expires_at"]["nullable"] is True
        assert asmet_message_columns["organization_id"]["nullable"] is True
        link_columns = {column["name"] for column in inspector.get_columns("constructive_max_link_challenges")}
        assert {"organization_id", "user_id", "payload_hash", "expires_at", "consumed_at"} <= link_columns
    finally:
        engine.dispose()


def test_core_client_registry_can_downgrade_to_previous_head(tmp_path: Path):
    root = Path(__file__).resolve().parents[2]
    backend = root / "backend"
    database_url = f"sqlite:///{(tmp_path / 'core-client-registry-downgrade.sqlite3').as_posix()}"

    upgraded = _run_alembic(root, backend, database_url, "upgrade", "0081_bank_bridge_instances")
    assert upgraded.returncode == 0, upgraded.stdout + upgraded.stderr
    upgraded = _run_alembic(root, backend, database_url, "upgrade", "head")
    assert upgraded.returncode == 0, upgraded.stdout + upgraded.stderr

    downgraded = _run_alembic(root, backend, database_url, "downgrade", "0081_bank_bridge_instances")
    assert downgraded.returncode == 0, downgraded.stdout + downgraded.stderr
    current = _run_alembic(root, backend, database_url, "current")
    assert current.returncode == 0, current.stdout + current.stderr
    assert "0081_bank_bridge_instances" in current.stdout

    engine = create_engine(database_url)
    try:
        inspector = inspect(engine)
        assert "core_clients" not in inspector.get_table_names()
        assert "core_client_instructions" not in inspector.get_table_names()
        assert "client_id" not in {column["name"] for column in inspector.get_columns("constructive_bank_bridge_instances")}
    finally:
        engine.dispose()


def test_event_core_contours_revision_supports_fresh_sqlite_upgrade(tmp_path: Path):
    root = Path(__file__).resolve().parents[2]
    backend = root / "backend"
    database_url = f"sqlite:///{(tmp_path / 'event-core-contours.sqlite3').as_posix()}"

    previous = _run_alembic(root, backend, database_url, "upgrade", "0071_constructive_material_movements")
    assert previous.returncode == 0, previous.stdout + previous.stderr

    result = _run_alembic(root, backend, database_url, "upgrade", "0072_event_core_business_contours")
    assert result.returncode == 0, result.stdout + result.stderr

    engine = create_engine(database_url)
    try:
        inspector = inspect(engine)
        task_columns = {column["name"] for column in inspector.get_columns("core_tasks")}
        assert {"constructive_object_id", "constructive_employee_id", "constructive_source_message_id"} <= task_columns
        foreign_keys = inspector.get_foreign_keys("core_tasks")
        assert any(item["name"] == "fk_core_tasks_constructive_object" for item in foreign_keys)
        assert any(item["name"] == "fk_core_tasks_constructive_employee" for item in foreign_keys)
        assert "constructive_tool_movements" in inspector.get_table_names()
    finally:
        engine.dispose()

    rollback = _run_alembic(root, backend, database_url, "downgrade", "0047_auth_sessions")
    assert rollback.returncode == 0, rollback.stdout + rollback.stderr
    engine = create_engine(database_url)
    try:
        assert "constructive_max_link_challenges" not in inspect(engine).get_table_names()
        assert "constructive_max_bindings" not in inspect(engine).get_table_names()
        assert "track" not in {column["name"] for column in inspect(engine).get_columns("product_opportunities")}
    finally:
        engine.dispose()


def test_payment_import_trace_migration_preserves_existing_payment_rows(tmp_path: Path):
    root = Path(__file__).resolve().parents[2]
    backend = root / "backend"
    database_url = f"sqlite:///{(tmp_path / 'payment-import-trace.sqlite3').as_posix()}"
    previous = _run_alembic(root, backend, database_url, "upgrade", "0059_constructive_employee_payments")
    assert previous.returncode == 0, previous.stdout + previous.stderr

    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO constructive_employee_payments "
            "(id,space_id,employee_id,paid_on,amount,source,status,created_by,created_at,updated_at) VALUES "
            "('legacy-payment','space','employee','2026-01-02',1250.50,'manual','ACTIVE','user','2026-01-02','2026-01-02'),"
            "('legacy-cash-payment','space','employee','2026-01-03',900,'cash','ACTIVE','user','2026-01-03','2026-01-03')"
        )
    engine.dispose()

    upgraded = _run_alembic(root, backend, database_url, "upgrade", "0060_constructive_payment_import_trace")
    assert upgraded.returncode == 0, upgraded.stdout + upgraded.stderr
    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            row = connection.exec_driver_sql(
                "SELECT id,amount,source,payment_method,source_file_sha256,source_row FROM constructive_employee_payments WHERE id='legacy-payment'"
            ).one()
            cash_row = connection.exec_driver_sql(
                "SELECT source,payment_method FROM constructive_employee_payments WHERE id='legacy-cash-payment'"
            ).one()
        assert row == ("legacy-payment", 1250.5, "manual", "unknown", None, None)
        assert cash_row == ("other", "cash")
        constraints = inspect(engine).get_unique_constraints("constructive_employee_payments")
        assert any(item["name"] == "uq_constructive_payment_source_row" for item in constraints)
    finally:
        engine.dispose()
    downgrade = _run_alembic(root, backend, database_url, "downgrade", "0059_constructive_employee_payments")
    assert downgrade.returncode != 0
    assert "Refusing to remove payment provenance while payment facts exist" in downgrade.stderr
    assert "0060_constructive_payment_import_trace" in _run_alembic(root, backend, database_url, "current").stdout


def test_initial_migration_orders_all_foreign_key_dependencies_before_message_drafts():
    root = Path(__file__).resolve().parents[2]
    migration = runpy.run_path(str(root / "backend/migrations/versions/0001_initial.py"))
    tables = migration["INITIAL_TABLES"]

    assert tables.index("community_style_profiles") < tables.index("human_writing_runs")
    assert tables.index("human_writing_runs") < tables.index("human_writing_variants")
    assert tables.index("human_writing_variants") < tables.index("message_drafts")


def test_legacy_masked_max_audits_never_grant_binding_even_with_same_last_four(tmp_path: Path):
    root = Path(__file__).resolve().parents[2]
    backend = root / "backend"
    database_url = f"sqlite:///{(tmp_path / 'max-backfill.sqlite3').as_posix()}"
    previous = _run_alembic(root, backend, database_url, "upgrade", "0047_auth_sessions")
    assert previous.returncode == 0, previous.stdout + previous.stderr
    engine = create_engine(database_url)
    with Session(engine) as db:
        users = [
            User(email="migration-max-a@example.test", name="Max A", password_hash="hash", max_user_id="123456789"),
            User(email="migration-max-b@example.test", name="Max B", password_hash="hash", max_user_id="987656789"),
        ]
        db.add_all(users)
        db.flush()
        workspaces = [Workspace(name=f"Org {index}", slug=f"max-migration-{index}", owner_id=users[index].id) for index in range(2)]
        db.add_all(workspaces)
        db.flush()
        organization_ids = [f"migration-org-{index}" for index in range(2)]
        for index, workspace in enumerate(workspaces):
            db.execute(sa.text(
                "INSERT INTO constructive_organizations (id,workspace_id,name,status,created_at,updated_at) "
                "VALUES (:id,:workspace_id,:name,'ACTIVE',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"
            ), {"id": organization_ids[index], "workspace_id": workspace.id, "name": workspace.name})
            db.execute(sa.text(
                "INSERT INTO constructive_cabinets (id,organization_id,user_id,role,status,created_at,updated_at) "
                "VALUES (:id,:organization_id,:user_id,'CREATOR','ACTIVE',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"
            ), {"id": f"migration-cabinet-{index}", "organization_id": organization_ids[index], "user_id": users[index].id})
        now = datetime.utcnow()
        for index in range(2):
            db.add(AuditEvent(
                workspace_id=workspaces[index].id, actor_id=users[index].id, action="constructive.max.identity.bound",
                entity_type="User", entity_id=users[index].id,
                after_state={"max_user_id_masked": "••••6789"},
                metadata_json={"organization_id": organization_ids[index]},
                created_at=now,
            ))
            now += timedelta(seconds=1)
        db.commit()
        expected = [(organization_ids[index], users[index].id, users[index].max_user_id) for index in range(2)]
    engine.dispose()
    upgraded = _run_alembic(root, backend, database_url, "upgrade", "0068_constructive_max_identity_backfill")
    assert upgraded.returncode == 0, upgraded.stdout + upgraded.stderr
    engine = create_engine(database_url)
    with Session(engine) as db:
        assert db.scalars(select(ConstructiveMaxBinding)).all() == []
        for organization_id, _, sender_id in expected:
            assert resolve_constructive_sender(db, organization_id, sender_id) is None
    engine.dispose()
    rollback = _run_alembic(root, backend, database_url, "downgrade", "0047_auth_sessions")
    assert rollback.returncode != 0
    assert "Cannot downgrade Constructive spaces while existing data depends on them" in rollback.stderr
    assert "0049_constructive_unbound_space" in _run_alembic(root, backend, database_url, "current").stdout


def test_constructive_space_migration_backfills_all_organizations_for_same_owner(tmp_path: Path):
    root = Path(__file__).resolve().parents[2]
    backend = root / "backend"
    database_url = f"sqlite:///{(tmp_path / 'constructive-space-backfill.sqlite3').as_posix()}"
    previous = _run_alembic(root, backend, database_url, "upgrade", "0048_constructive_integrations")
    assert previous.returncode == 0, previous.stdout + previous.stderr

    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO users (id,email,name,password_hash,status,created_at,updated_at) VALUES "
            "('owner','owner@example.test','Owner','hash','ACTIVE','2026-01-01','2026-01-01'),"
            "('owner-alt','owner-alt@example.test','Owner Alt','hash','ACTIVE','2026-01-01','2026-01-01'),"
            "('master','master@example.test','Master','hash','ACTIVE','2026-01-01','2026-01-01')"
        )
        connection.exec_driver_sql(
            "INSERT INTO workspaces (id,name,slug,owner_id,status,timezone,default_language,created_at,updated_at) VALUES "
            "('workspace-a','A','owner-a','owner','ACTIVE','Asia/Krasnoyarsk','ru','2026-01-01','2026-01-01'),"
            "('workspace-b','B','owner-b','owner','ACTIVE','Asia/Krasnoyarsk','ru','2026-01-01','2026-01-01')"
        )
        connection.exec_driver_sql(
            "INSERT INTO constructive_organizations (id,workspace_id,name,status,created_at,updated_at) VALUES "
            "('org-a','workspace-a','Org A','ACTIVE','2026-01-01','2026-01-01'),"
            "('org-b','workspace-b','Org B','ACTIVE','2026-01-01','2026-01-01')"
        )
        connection.exec_driver_sql(
            "INSERT INTO constructive_cabinets (id,organization_id,user_id,role,status,created_at,updated_at) VALUES "
            "('creator-a','org-a','owner','CREATOR','ACTIVE','2026-01-01','2026-01-01'),"
            "('creator-b','org-b','owner','CREATOR','ACTIVE','2026-01-01','2026-01-01'),"
            "('creator-alt-a','org-a','owner-alt','CREATOR','ACTIVE','2026-01-01','2026-01-01'),"
            "('creator-alt-b','org-b','owner-alt','CREATOR','ACTIVE','2026-01-01','2026-01-01'),"
            "('master-b','org-b','master','MASTER','ACTIVE','2026-01-01','2026-01-01')"
        )
        connection.exec_driver_sql(
            "INSERT INTO constructive_objects (id,organization_id,name,normalized_name,status,created_at,updated_at) VALUES "
            "('object-a','org-a','North','north','ACTIVE','2026-01-01','2026-01-01'),"
            "('object-b','org-b','North','north','ACTIVE','2026-01-01','2026-01-01')"
        )
        connection.exec_driver_sql(
            "INSERT INTO constructive_employees (id,organization_id,full_name,role,status,created_at,updated_at) VALUES "
            "('employee-a','org-a','Worker A','WORKER','ACTIVE','2026-01-01','2026-01-01'),"
            "('employee-b','org-b','Worker B','WORKER','ACTIVE','2026-01-01','2026-01-01')"
        )
    engine.dispose()

    upgraded = _run_alembic(root, backend, database_url, "upgrade", "head")
    assert upgraded.returncode == 0, upgraded.stdout + upgraded.stderr
    engine = create_engine(database_url)
    try:
        inspector = inspect(engine)
        assert "0083_core_vision_memory (head)" in _run_alembic(root, backend, database_url, "current").stdout
        with Session(engine) as db:
            spaces = db.execute(sa.text("SELECT id, owner_id FROM constructive_spaces")).all()
            members = db.execute(sa.text("SELECT user_id, role FROM constructive_space_members ORDER BY user_id")).all()
            assert len(spaces) == 1
            space_id, owner_id = spaces[0]
            assert owner_id == "owner"
            assert members == [("master", "MASTER"), ("owner", "CREATOR"), ("owner-alt", "CREATOR")]
            assert db.execute(sa.text("SELECT id, space_id FROM constructive_objects ORDER BY id")).all() == [
                ("object-a", space_id), ("object-b", space_id)
            ]
            assert db.execute(sa.text("SELECT id, space_id FROM constructive_employees ORDER BY id")).all() == [
                ("employee-a", space_id), ("employee-b", space_id)
            ]
        assert "organization_id" in {column["name"] for column in inspector.get_columns("constructive_objects")}
    finally:
        engine.dispose()


@pytest.mark.parametrize("guard", ["active_binding", "duplicate_object_name"])
def test_failed_downgrade_keeps_full_constructive_integration_schema(tmp_path: Path, guard: str):
    root = Path(__file__).resolve().parents[2]
    backend = root / "backend"
    database_url = f"sqlite:///{(tmp_path / f'downgrade-{guard}.sqlite3').as_posix()}"
    upgraded = _run_alembic(root, backend, database_url, "upgrade", "0068_constructive_max_identity_backfill")
    assert upgraded.returncode == 0, upgraded.stdout + upgraded.stderr
    engine = create_engine(database_url)
    with Session(engine) as db:
        owner = User(email=f"{guard}@example.test", name="Owner", password_hash="hash")
        db.add(owner)
        db.flush()
        workspaces = [Workspace(name=f"{guard} {index}", slug=f"{guard}-{index}", owner_id=owner.id) for index in range(2)]
        db.add_all(workspaces)
        db.flush()
        organizations = [ConstructiveOrganization(name=workspace.name, workspace_id=workspace.id) for workspace in workspaces]
        db.add_all(organizations)
        db.flush()
        if guard == "active_binding":
            db.add(ConstructiveMaxBinding(organization_id=organizations[0].id, user_id=owner.id, max_user_id="123456789"))
        else:
            db.add_all([ConstructiveObject(organization_id=org.id, name="Same", normalized_name="same", address="A") for org in organizations])
        db.commit()
    engine.dispose()
    blocked = _run_alembic(root, backend, database_url, "downgrade", "0047_auth_sessions")
    assert blocked.returncode != 0
    assert ("Cannot downgrade while Constructive MAX bindings exist" if guard == "active_binding" else "Cannot restore global object-name uniqueness") in blocked.stderr
    current = _run_alembic(root, backend, database_url, "current")
    assert "0048_constructive_integrations" in current.stdout
    engine = create_engine(database_url)
    try:
        inspector = inspect(engine)
        assert {"constructive_max_bindings", "constructive_max_link_challenges", "constructive_detected_entity_evidence"} <= set(inspector.get_table_names())
        assert any(set(item["column_names"]) == {"organization_id", "normalized_name"} for item in inspector.get_unique_constraints("constructive_objects"))
    finally:
        engine.dispose()


def test_documents_compatibility_downgrade_preserves_0069_tables():
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    directory = Path(__file__).resolve().parents[1] / "migrations" / "versions"
    compatibility = runpy.run_path(str(directory / "0074_constructive_object_documents.py"))
    engine = create_engine("sqlite:///:memory:")
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE constructive_object_documents (id VARCHAR(36) PRIMARY KEY)"
            )
            connection.exec_driver_sql(
                "CREATE TABLE constructive_object_document_versions (id VARCHAR(36) PRIMARY KEY)"
            )
            connection.exec_driver_sql(
                "INSERT INTO constructive_object_documents (id) VALUES ('existing')"
            )
            context = MigrationContext.configure(connection)
            with Operations.context(context):
                compatibility["upgrade"]()
                compatibility["downgrade"]()
            assert connection.exec_driver_sql(
                "SELECT id FROM constructive_object_documents"
            ).scalar_one() == "existing"
            assert inspect(connection).has_table("constructive_object_document_versions")
    finally:
        engine.dispose()
