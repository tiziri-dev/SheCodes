# Manuel court — compte de démonstration

1. Depuis la racine du dépôt, créer `.env` à partir de `.env.example` et remplacer `JWT_SECRET` par une valeur aléatoire d'au moins 32 caractères. Ne jamais publier `.env`.
2. Démarrer les conteneurs : `docker compose up --build -d`.
3. Créer la table utilisateur et un compte : `docker compose exec app python -m scripts.init_demo_user`. Le script demande l'email, le nom, le rôle et le mot de passe sans afficher ce dernier.
4. Ouvrir `http://localhost:8000/login`, saisir les identifiants et vérifier l'accès à `/dashboard`.
5. Ouvrir `http://localhost:8000/docs` pour tester l'API. `/health` vérifie le serveur ; `/ready` vérifie PostgreSQL.
6. Pour voir les logs : `docker compose logs -f app`.
7. Pour une sauvegarde sur Linux, macOS ou Git Bash : `bash scripts/backup_db.sh`. Pour restaurer dans une base de démonstration vide : `bash scripts/restore_db.sh backup/NOM_DU_FICHIER.sql`.

Un étudiant ou un enseignant ne doit pas pouvoir appeler `/auth/admin-check` ni `/metrics`. Les pages de planification et de consultation seront reliées à l'API métier lorsque le backend sera intégré.