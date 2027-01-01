# Documentation et Preuves de la Chaîne CI/CD

**Projet :** SheCodes EDT (Gestion des emplois du temps)
**Responsable DevOps :** Kerkadi Tiziri (`tiziri-dev`)
**Date :** 29 décembre 2026
**Dépôt :** https://github.com/tiziri-dev/SheCodes

---

## 1. Objectif de la chaîne CI/CD

Automatiser la vérification du code, l'exécution des tests, la construction et la publication de l'application conteneurisée, et le déploiement sur un environnement séparé avec rollback possible.

---

## 2. Architecture du pipeline (GitHub Actions)

Fichier : `.github/workflows/ci.yml`

### Déclencheurs
- `push` sur `main`, `develop`, `feature/**`
- `pull_request` vers `main` et `develop`

### Jobs

| Job | Rôle | Condition |
|---|---|---|
| `lint-and-test` | Python 3.11 + dépendances, **Ruff** (`ruff check app/ tests/`), **Pytest** (`pytest tests/ -v`) | Tous les déclencheurs |
| `build` | Build image Docker **sans push** (`push: false`), tags `latest` + `${{ github.sha }}` | Après `lint-and-test` |
| `push` | Build + **push Docker Hub** (`latest`, `v1.0`, `${{ github.sha }}`) | Uniquement sur `push` vers `main`, après `lint-and-test` + `build` |

### Durcissement (T2)
- Déclencheurs élargis aux branches `feature/**`.
- Build systématique sur PR/feature/develop **sans publication**.
- Publication Docker Hub **uniquement sur `main`** et si les tests sont verts.
- **Tag immuable** = SHA du commit (`${{ github.sha }}`), pour un rollback précis.
- Suppression des tolérances (`|| true`) → pipeline **bloquant**.
- Logs Pytest explicites (`-v`).

---

## 3. Preuves de fonctionnement

### Preuve 1 — CI verte sur `develop`
- Run **#42** (commit `7d47ab4`, branche `develop`) : `lint-and-test` ✅, `build` ✅, `push` ⏭️ skipped (normal hors `main`).
- Capture : onglet Actions, run #42.
- Lien : https://github.com/tiziri-dev/SheCodes/actions

### Preuve 2 — CI verte sur `main`
- Merge de la release intermédiaire (`develop → main`) : `lint-and-test` ✅, `build` ✅, `push` ✅.
- Publication Docker Hub automatique.
- Capture : onglet Actions, run sur `main`.

### Preuve 3 — CI rouge volontaire
- Un test d'échec volontaire (`assert 1 == 2`) a été introduit sur une branche de test.
- Le pipeline est passé au rouge et a bloqué la livraison.
- Modification annulée ensuite.
- Capture : onglet Actions, run rouge.

### Preuve 4 — Image Docker publiée
- Lien : https://hub.docker.com/r/tiziridev/shecodes-edt/tags
- Tags publiés : `latest`, `v1.0`, `6160f03640bca09c1beae54fa26a033e5a1deb91` (SHA du commit — tag immuable).
- Capture : page Docker Hub → tags.

---

## 4. Tests automatisés intégrés
- **Backend :** `pytest tests/ -v` → **6 passed, 7 skipped** (les 7 tests de conflits sont ignorés tant que `conflict_detector.py` (A2) n'est pas intégré).
- **Frontend :** tests visuels/manuels en accord avec Malak. Playwright identifié comme amélioration.

---

## 5. Machine vierge + seed (T3)

Commandes :
```bash
docker compose down -v
Copy-Item .env.example .env -Force
notepad .env  # JWT_SECRET ≥ 32 car., DEMO_USER_PASSWORD ≥ 12 car.
docker compose up --build -d
docker compose ps
curl.exe http://localhost:8000/health
curl.exe http://localhost:8000/ready
docker compose exec db psql -U shecodes -d edt_db -c "\dt"




---

## Preuve E7 — Tests de conflits en CI

- `tests/test_conflicts.py` : skip supprimé, import `app.services.conflits.detecter_conflits`
- `pytest tests/ -v` → **17 passed, 0 skipped** (7 conflits + 4 RBAC + 6 sécurité)
- Run Actions sur `develop` : `lint-and-test` ✅, `build` ✅
- Commit : `2462fc0` (test(ci): activer les 7 tests de conflits (E7))

---

## Preuve — Seed 5 comptes

- `python -m app.seed.demo_data` → 5 comptes créés :
  - `admin@univ-bejaia.dz` (admin)
  - `scolarite@univ-bejaia.dz` (scolarite)
  - `responsable@univ-bejaia.dz` (responsable_departement)
  - `enseignant@univ-bejaia.dz` (enseignant)
  - `etudiant@univ-bejaia.dz` (etudiant)
- `SELECT email, role FROM utilisateurs` → 5 lignes

---

## Preuve — Routes /api/* exposées

- `include_router(creer_routeur_metier())` dans `app/main.py` (fix commit `54a2981`)
- `/api/dashboard` → 401 (route exposée, authentification requise)
- Swagger `/docs` montre les routes `/api/*` (admin, consultation, dashboard, référentiels, séances, versions)