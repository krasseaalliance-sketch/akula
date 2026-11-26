from app.models import SupportThread
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app import support_api


def test_thread_returns_existing_row_after_concurrent_insert_conflict(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{(tmp_path / 'support.sqlite3').as_posix()}")
    SupportThread.__table__.create(engine)
    user = type("UserRef", (), {"id": "user-1", "name": "QA"})()
    workspace = type("WorkspaceRef", (), {"id": "workspace-1", "name": "QA"})()
    try:
        with Session(engine) as db:
            existing = SupportThread(
                workspace_id=workspace.id,
                user_id=user.id,
                campaign_id="campaign-1",
                topic_title="QA · Campaign",
            )
            db.add(existing)
            db.commit()
            monkeypatch.setattr(
                support_api,
                "_campaign_title",
                lambda *_args: ("campaign-1", "Campaign"),
            )
            query_scalar = db.scalar
            scalar_calls = 0

            def concurrent_miss(statement):
                nonlocal scalar_calls
                scalar_calls += 1
                if scalar_calls == 1:
                    return None
                return query_scalar(statement)

            monkeypatch.setattr(db, "scalar", concurrent_miss)
            actual = support_api._thread(db, user, workspace, "campaign-1")

            assert actual.id == existing.id
            assert scalar_calls == 2
    finally:
        engine.dispose()
