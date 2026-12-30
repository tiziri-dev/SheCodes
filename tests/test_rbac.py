"""Tests RBAC : 401/403 de base. Cross-groupe en attente de la route d'Alyssa."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.database import Base, get_db
from app.main import app
from app.models.utilisateur import Admin, Etudiant
from app.security import hash_password


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-secret-long-et-aleatoire-pour-les-tests-123")
    monkeypatch.setenv("TESTING", "1")
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    with session_factory() as db:
        db.add_all([
            Admin(
                matricule="ADM-001", nom="Admin", prenom="Demo",
                email="admin@univ-bejaia.dz",
                mot_de_passe_hash=hash_password("mot-de-passe-demo"),
                actif=True,
            ),
            Etudiant(
                matricule="ETU-001", nom="Etudiant", prenom="Demo",
                email="etudiant@univ-bejaia.dz",
                mot_de_passe_hash=hash_password("mot-de-passe-demo"),
                actif=True,
            ),
        ])
        db.commit()

    def override_get_db():
        with session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client, session_factory
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def _login(http, email, password="mot-de-passe-demo"):
    r = http.post("/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


def test_401_sans_session(client):
    http, _ = client
    assert http.get("/auth/me").status_code == 401
    assert http.get("/metrics").status_code == 401
    assert http.get("/auth/admin-check").status_code == 401


def test_403_etudiant_sur_admin(client):
    http, _ = client
    _login(http, "etudiant@univ-bejaia.dz")
    assert http.get("/auth/admin-check").status_code == 403
    assert http.get("/metrics").status_code == 403


def test_admin_autorise(client):
    http, _ = client
    _login(http, "admin@univ-bejaia.dz")
    assert http.get("/auth/admin-check").status_code == 200
    assert http.get("/metrics").status_code == 200