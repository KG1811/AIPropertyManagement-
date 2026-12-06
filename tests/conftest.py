"""Pytest fixtures providing an isolated test database and FastAPI TestClient."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from backend.database.session import Base, get_db
from backend.main import app
from backend.models.auth import Role, User
from backend.security.auth import ROLE_PERMISSIONS, create_access_token, hash_password


@pytest.fixture(scope="function")
def db_session(tmp_path):
    db_file = tmp_path / "test_propertyops.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
    db = TestingSessionLocal()

    # Seed roles and test users
    role_map = {}
    for r_name, perms in ROLE_PERMISSIONS.items():
        role = Role(name=r_name, description=r_name, permissions_json="[]")
        db.add(role)
        db.flush()
        role_map[r_name] = role

    admin = User(
        email="admin@test.local",
        full_name="Test Admin",
        hashed_password=hash_password("TestPass@123"),
        role_id=role_map["ADMIN"].id,
        is_active=True,
    )
    viewer = User(
        email="viewer@test.local",
        full_name="Test Viewer",
        hashed_password=hash_password("TestPass@123"),
        role_id=role_map["VIEWER"].id,
        is_active=True,
    )
    db.add_all([admin, viewer])
    db.commit()

    try:
        yield db
    finally:
        db.close()
        engine.dispose()


@pytest.fixture(scope="function")
def client(db_session):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def admin_headers(db_session):
    admin = db_session.query(User).filter(User.email == "admin@test.local").first()
    token = create_access_token(subject=admin.id, role="ADMIN")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def viewer_headers(db_session):
    viewer = db_session.query(User).filter(User.email == "viewer@test.local").first()
    token = create_access_token(subject=viewer.id, role="VIEWER")
    return {"Authorization": f"Bearer {token}"}
