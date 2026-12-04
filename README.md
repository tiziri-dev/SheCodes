# SheCodes — contribution sécurité, documentation et observabilité

Application de gestion des emplois du temps du département. Cette contribution apporte une table de comptes, une authentification par mot de passe haché et JWT, un contrôle des rôles, des routes de santé, des logs JSON, un premier indicateur et des scripts de sauvegarde/restauration PostgreSQL.

## Démarrage rapide

1. Copier `.env.example` vers `.env` et donner à `JWT_SECRET` une valeur aléatoire d'au moins 32 caractères. Exemple de génération : `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
2. Lancer `docker compose up --build -d` depuis la racine du dépôt.
3. Créer un compte : `docker compose exec app python -m scripts.init_demo_user`.
4. Ouvrir `http://localhost:8000/login`, `http://localhost:8000/docs`, `http://localhost:8000/health` et `http://localhost:8000/ready`.
5. Exécuter `pytest tests/test_security.py -v` dans un environnement Python où `requirements.txt` est installé.

Voir `docs/API.md` et `docs/USER_MANUAL.md`. La base PostgreSQL est conservée dans le volume Docker `db_data`. Les scripts `scripts/backup_db.sh` et `scripts/restore_db.sh` servent à sauvegarder et restaurer une base de démonstration.