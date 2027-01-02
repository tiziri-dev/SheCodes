"""Tests RBAC : 401/403 de base + test cross-groupe."""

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


def test_etudiant_ne_voit_que_son_groupe(client):
    """L'étudiant voit la séance publiée de G1, jamais celle de G2."""
    from datetime import date, time

    from app.models import (
        Creneau, Cycle, Groupe, Module, Promotion, Seance, Section,
        StatutVersion, TypeSalle, TypeSeance, VersionEmploiDuTemps,
    )

    http, sessions = client
    with sessions() as db:
        promo = Promotion(
            code="P1", cycle=Cycle.lmd, filiere="Info",
            niveau="L3", annee_universitaire="2026-2027",
        )
        db.add(promo)
        db.flush()
        section = Section(promotion_id=promo.id, code="S1", effectif=30)
        db.add(section)
        db.flush()
        g1 = Groupe(section_id=section.id, code="G1", effectif=15)
        g2 = Groupe(section_id=section.id, code="G2", effectif=15)
        module = Module(
            code="ALGO", intitule="Algo", semestre="S1",
            volume_horaire_prevu=45, type_salle_requis=TypeSalle.td,
        )
        creneau = Creneau(
            jour_semaine="lundi", heure_debut=time(8), heure_fin=time(10)
        )
        version = VersionEmploiDuTemps(
            promotion_id=promo.id, numero_version=1, statut=StatutVersion.publiee
        )
        db.add_all([g1, g2, module, creneau, version])
        db.flush()
        for groupe in (g1, g2):
            db.add(Seance(
                version_id=version.id, module_id=module.id,
                creneau_id=creneau.id, groupe_id=groupe.id,
                date_seance=date(2027, 1, 4), type_seance=TypeSeance.td,
            ))
        db.query(Etudiant).filter_by(email="etudiant@univ-bejaia.dz").one().groupe_id = g1.id
        db.commit()
        g1_id = g1.id

    _login(http, "etudiant@univ-bejaia.dz")
    reponse = http.get("/api/seances")
    assert reponse.status_code == 200
    assert [s["groupe_id"] for s in reponse.json()] == [g1_id]


def test_403_sans_jeton_csrf(client):
    http, _ = client
    session = _login(http, "admin@univ-bejaia.dz")
    assert http.post("/api/versions", json={"promotion_id": 1}).status_code == 403
    reponse = http.post(
        "/api/versions", json={"promotion_id": 1},
        headers={"X-CSRF-Token": session["csrf_token"]},
    )
    assert reponse.status_code == 404  # CSRF accepte, promotion inexistante


def test_jwt_secret_prioritaire(monkeypatch):
    from app.security import jwt_secret

    monkeypatch.setenv("SECRET_KEY", "change-me-in-production")
    monkeypatch.setenv("JWT_SECRET", "s" * 40)
    assert jwt_secret() == "s" * 40
