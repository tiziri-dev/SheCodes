"""Vérifie les parcours de sécurité et d'observabilité réellement exposés."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.database import Base, get_db
from app.main import app
from app.models.utilisateur import Admin, Etudiant, Utilisateur
from app.security import create_token, hash_password, jwt_secret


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
                matricule="ADM-001",
                nom="Admin",
                prenom="Demo",
                email="admin@univ-bejaia.dz",
                mot_de_passe_hash=hash_password("mot-de-passe-demo"),
                actif=True,
            ),
            Etudiant(
                matricule="ETU-001",
                nom="Etudiant",
                prenom="Demo",
                email="etudiant@univ-bejaia.dz",
                mot_de_passe_hash=hash_password("mot-de-passe-demo"),
                actif=True,
            ),
            Admin(
                matricule="INA-001",
                nom="Inactif",
                prenom="Demo",
                email="inactif@univ-bejaia.dz",
                mot_de_passe_hash=hash_password("mot-de-passe-demo"),
                actif=False,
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


def test_login_dashboard_and_logout(client):
    http, _ = client
    assert http.get("/dashboard", follow_redirects=False).status_code == 401
    response = http.post(
        "/auth/login",
        data={"username": "admin@univ-bejaia.dz", "password": "mot-de-passe-demo"},
    )
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert "HttpOnly" in response.headers["set-cookie"]
    assert http.get("/auth/me").json()["role"] == "admin"
    assert http.get("/dashboard").status_code == 200
    assert http.get("/auth/logout").status_code == 200
    assert http.get("/auth/me").status_code == 401


def test_bad_password_and_inactive_account(client):
    http, _ = client
    for username, password in [
        ("admin@univ-bejaia.dz", "incorrect"),
        ("inactif@univ-bejaia.dz", "mot-de-passe-demo"),
    ]:
        assert (
            http.post(
                "/auth/login", data={"username": username, "password": password}
            ).status_code
            == 401
        )


def test_role_denied_and_allowed(client):
    http, _ = client
    http.post(
        "/auth/login",
        data={"username": "etudiant@univ-bejaia.dz", "password": "mot-de-passe-demo"},
    )
    assert http.get("/auth/admin-check").status_code == 403
    assert http.get("/metrics").status_code == 403

    http.post(
        "/auth/login",
        data={"username": "admin@univ-bejaia.dz", "password": "mot-de-passe-demo"},
    )
    assert http.get("/auth/admin-check").status_code == 200
    assert "http_requests_by_status" in http.get("/metrics").json()


def test_invalid_token_and_disabled_user_token(client):
    http, sessions = client
    assert (
        http.get("/auth/me", headers={"Authorization": "Bearer invalid"}).status_code
        == 401
    )
    with sessions() as db:
        user = db.query(Utilisateur).filter_by(email="inactif@univ-bejaia.dz").one()
        token = create_token(user)
    assert (
        http.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code
        == 401
    )


def test_health_and_database_readiness(client):
    http, _ = client
    assert http.get("/health").json() == {"status": "ok"}
    assert http.get("/ready").json() == {"status": "ok", "database": "ok"}


def test_weak_secret_is_rejected(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "change_me")
    with pytest.raises(RuntimeError):
        jwt_secret()


def test_connexion_bloquee_apres_cinq_echecs(client):
    from app.limite_connexion import reinitialiser

    http, _ = client
    reinitialiser()
    try:
        mauvais = {"username": "admin@univ-bejaia.dz", "password": "incorrect"}
        bon = {**mauvais, "password": "mot-de-passe-demo"}
        assert [http.post("/auth/login", data=mauvais).status_code for _ in range(5)] == [401] * 5
        # Le 6e essai est refuse, meme avec le bon mot de passe.
        reponse = http.post("/auth/login", data=bon)
        assert reponse.status_code == 429
        assert int(reponse.headers["retry-after"]) > 0
        # Un autre compte n'est pas bloque.
        autre = {"username": "etudiant@univ-bejaia.dz", "password": "mot-de-passe-demo"}
        assert http.post("/auth/login", data=autre).status_code == 200
    finally:
        reinitialiser()


def test_en_tetes_de_securite(client):
    http, _ = client
    en_tetes = http.get("/login").headers
    assert en_tetes["x-frame-options"] == "DENY"
    assert en_tetes["x-content-type-options"] == "nosniff"
    assert "frame-ancestors 'none'" in en_tetes["content-security-policy"]
    assert "content-security-policy" not in http.get("/docs").headers
