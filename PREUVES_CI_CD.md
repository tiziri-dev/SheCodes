# Documentation et Preuves de la Chaîne CI/CD

**Projet :** SheCodes EDT (Gestion des emplois du temps)
**Responsable DevOps :** Kerkadi Tiziri
**Date :** 04 Décembre 2026

## 1. Objectif de la chaîne CI/CD
L'objectif est d'automatiser la vérification du code, l'exécution des tests et la publication de l'application conteneurisée pour garantir une livraison rapide, fiable et sans erreur.

## 2. Architecture du Pipeline (GitHub Actions)
Le pipeline est configuré dans le fichier `.github/workflows/ci.yml`. Il se déclenche à chaque `push` et `pull_request` sur les branches `main` et `develop`.

Il est composé de deux grands jobs :
1. **`lint-and-test`** (Intégration Continue) :
   - Installation de Python 3.11 et des dépendances (`requirements.txt`).
   - Analyse statique du code avec **Ruff**.
   - Exécution des tests automatisés avec **Pytest**.
2. **`build-and-push`** (Livraison Continue) :
   - Déclenché uniquement si on est sur la branche `main` ET si les tests sont passés.
   - Construction de l'image Docker.
   - Publication automatique de l'image sur **Docker Hub**.

## 3. Preuves de Fonctionnement

### Preuve 1 : Pipeline au vert (Succès)
- **Description :** À chaque modification validée, le pipeline s'exécute et passe au vert, garantissant que le code est sain.
- **Capture d'écran :** *(À insérer : capture de l'onglet Actions avec les coches vertes)*
- **Lien :** https://github.com/tiziri-dev/SheCodes/actions

### Preuve 2 : Pipeline au rouge (Échec simulé)
- **Description :** Pour prouver la fiabilité du pipeline, un test d'échec a été volontairement introduit (`assert 1 == 2`). Le pipeline a immédiatement bloqué le processus et affiché une croix rouge, empêchant ainsi le déploiement d'un code défectueux.
- **Capture d'écran :** *(À insérer : capture de l'onglet Actions avec la croix rouge)*
- **Procédure de test :**
  1. Ajout d'une assertion fausse dans `tests/test_conflicts.py`.
  2. Push sur une branche de test.
  3. Vérification de l'échec sur GitHub Actions.
  4. Annulation de la modification.

###  Preuve 3 : Image Docker publiée
- **Description :** L'image finale de l'application a été construite et publiée avec succès sur Docker Hub.
- **Lien :** https://hub.docker.com/r/tiziridev/shecodes-edt
- **Tags disponibles :** `latest`, `v1.0`.

## 4. Tests automatisés intégrés
- **Tests Backend :** Exécutés via `pytest` (tests de sécurité, modèles, etc.).
- **Tests Frontend :** En accord avec Malak, les tests frontend sont principalement visuels/manuels (captures d'écran, vérification de l'export ICS). L'automatisation frontend (ex: Playwright) est identifiée comme perspective d'amélioration pour la suite du projet.

## 5. Conclusion
La chaîne CI/CD est pleinement fonctionnelle. Elle garantit que chaque modification du code est testée, que les erreurs sont détectées avant la fusion, et que l'image Docker finale est toujours à jour sur Docker Hub.


---

## Preuve — Release intermédiaire (PR develop → main)

- PR #XX relue par @Happyscloud
- Checks verts : lint-and-test ✅, build ✅, push ✅
- Merge sur `main` → publication Docker Hub automatique
- Tags publiés : `latest`, `v1.0`, `<sha du commit>` (tag immuable)
- Lien Docker Hub : https://hub.docker.com/r/tiziridev/shecodes-edt/tags