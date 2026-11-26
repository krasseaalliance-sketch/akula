from app.db import get_db
from app.main import app
from app.models import Base, User
from app.security import hash_password
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool


def test_login_issues_product_session_and_refresh_rotates_once():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    db = Session(engine)
    user = User(email="session-qa@example.test", name="Session QA", password_hash=hash_password("ephemeral-test-password"))
    db.add(user)
    db.commit()

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        login = client.post(
            "/api/auth/login",
            headers={"x-auth-product": "scout"},
            json={"email": user.email, "password": "ephemeral-test-password"},
        )
        assert login.status_code == 200
        login_tokens = login.json()
        assert login_tokens["refresh_token"]

        refresh = client.post(
            "/api/auth/refresh",
            headers={"x-auth-product": "scout"},
            json={"refresh_token": login_tokens["refresh_token"]},
        )
        assert refresh.status_code == 200
        refresh_tokens = refresh.json()
        assert refresh_tokens["refresh_token"] != login_tokens["refresh_token"]

        replay = client.post(
            "/api/auth/refresh",
            headers={"x-auth-product": "scout"},
            json={"refresh_token": login_tokens["refresh_token"]},
        )
        assert replay.status_code == 401

        logout = client.post(
            "/api/auth/logout",
            headers={"Authorization": f"Bearer {refresh_tokens['access_token']}"},
        )
        assert logout.status_code == 200
        me = client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {refresh_tokens['access_token']}"},
        )
        assert me.status_code == 401
    finally:
        app.dependency_overrides.pop(get_db, None)
        db.close()
        engine.dispose()
