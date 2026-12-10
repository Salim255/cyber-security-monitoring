"""Bootstrap fixtures stay in the isolated test database."""

from fastapi.testclient import TestClient
from sqlalchemy import select, func, create_engine
from sqlalchemy.orm import sessionmaker
from argon2 import PasswordHasher
from backend.app.main import app
from backend.app.core.database import Session, User, Organization, Membership, Base
from backend.app.services import bootstrap


def test_startup_creates_account_and_preserves_existing_password(monkeypatch):
    monkeypatch.setenv("BOOTSTRAP_ADMIN_ENABLED", "true")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_EMAIL", "bootstrap@example.test")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_PASSWORD", "fixture123")
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "bootstrap@example.test", "password": "fixture123"},
        )
        assert response.status_code == 200
        assert (
            client.post(
                "/api/v1/auth/register",
                json={"email": "short@example.test", "password": "fixture123"},
            ).status_code
            == 422
        )
        with Session() as s:
            account = s.scalar(
                select(User).where(User.email == "bootstrap@example.test")
            )
            original_hash = account.password
            assert original_hash != "fixture123"
            assert PasswordHasher().verify(original_hash, "fixture123")
            assert (
                s.scalar(
                    select(Membership).where(Membership.user_id == account.id)
                ).role
                == "Owner"
            )
            count = s.scalar(select(func.count()).select_from(Organization))
    monkeypatch.setenv("BOOTSTRAP_ADMIN_PASSWORD", "different123")
    with TestClient(app) as client:
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"email": "bootstrap@example.test", "password": "fixture123"},
            ).status_code
            == 200
        )
        with Session() as s:
            assert (
                s.scalar(
                    select(User).where(User.email == "bootstrap@example.test")
                ).password
                == original_hash
            )
            assert s.scalar(select(func.count()).select_from(Organization)) == count


def test_recreated_database_is_seeded_again(monkeypatch, tmp_path):
    engine = create_engine("sqlite:///" + str(tmp_path / "fresh.db"))
    factory = sessionmaker(engine)
    monkeypatch.setattr(bootstrap, "Session", factory)
    monkeypatch.setenv("BOOTSTRAP_ADMIN_ENABLED", "true")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_EMAIL", "fresh@example.test")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_PASSWORD", "fixture123")
    try:
        for _ in range(2):
            Base.metadata.create_all(engine)
            bootstrap.bootstrap_admin()
            bootstrap.bootstrap_admin()
            with factory() as s:
                assert s.scalar(select(func.count()).select_from(User)) == 1
                assert s.scalar(select(func.count()).select_from(Membership)) == 1
            Base.metadata.drop_all(engine)
    finally:
        engine.dispose()
