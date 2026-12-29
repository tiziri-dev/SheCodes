# SheCodes — Gestion des emplois du temps du département

Mini-projet DevOps — Université de Béjaïa — Thème 1

## 👥 Équipe

- Roubache Alyssa — Backend, PostgreSQL, modèles SQLAlchemy, API métier
- Hammad Malak Nour El Houda — Frontend, intégration API, tests fonctionnels
- Kerkadi Tiziri — Git, CI/CD, Docker, livraison et déploiement
- Ziani Yasmine — Sécurité, contrôle des accès, observabilité, sauvegarde et documentation

## 🎯 Objectif

Application web de gestion d'emplois du temps (cours, TD, TP) avec détection automatique des conflits (enseignant occupé, salle occupée, groupe déjà en cours, salle trop petite).

## 🏗️ Architecture

```
[Frontend Jinja2/JS] → [FastAPI] → [PostgreSQL]
                          ↓
              [GitHub Actions] → [Docker Hub] → [Docker Compose]
```

## 🚀 Démarrage rapide

1. Copier `.env.example` vers `.env` et donner à `JWT_SECRET` une valeur aléatoire d'au moins 32 caractères :
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
2. Lancer `docker compose up --build -d` depuis la racine du dépôt.
3. Créer un compte : `docker compose exec app python -m scripts.init_demo_user`.
4. Ouvrir :
   - `http://localhost:8000/login`
   - `http://localhost:8000/docs` (Swagger)
   - `http://localhost:8000/health`
   - `http://localhost:8000/ready`
5. Exécuter `pytest tests/test_security.py -v` dans un environnement où `requirements.txt` est installé.

## 🔐 Sécurité

- Auth JWT + rôles : `etudiant`, `enseignant`, `scolarite`, `responsable_departement`, `admin`
- Aucun secret dans le repo (`.env` ignoré, GitHub Secrets)
- Validation des entrées (Pydantic)
- Cookie `HttpOnly`, `Secure` en production, `SameSite=strict`
- Protection CSRF par double-submit cookie (`X-CSRF-Token`)
- Sauvegarde DB : `scripts/backup_db.sh` / `scripts/restore_db.sh`

## 📊 Observabilité

- Logs structurés JSON (sans mot de passe ni jeton)
- Route `/health` (serveur) et `/ready` (base)
- Indicateur suivi : `http_requests_by_status` sur `/metrics` (réservé admin)

## 📚 Documentation

- API : `docs/API.md`
- Manuel utilisateur : `docs/USER_MANUAL.md`
- Matrice RBAC : `docs/RBAC_MATRIX.md`

## 🔁 Pipeline CI/CD

`push/PR` → lint (ruff + hadolint) → tests (pytest) → build Docker → push Docker Hub → deploy

## 🧪 Tests

```bash
pytest tests/ -v --cov=app
```

## 📦 Base de données

La base PostgreSQL est conservée dans le volume Docker `db_data`. Les scripts `scripts/backup_db.sh` et `scripts/restore_db.sh` servent à sauvegarder et restaurer une base de démonstration.