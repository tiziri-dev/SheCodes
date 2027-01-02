# Sécurité et sauvegardes

## Mesures en place

| Risque | Protection | Où |
|---|---|---|
| Vol de la base | Mots de passe hachés avec PBKDF2-SHA256 | `app/security.py` |
| Essais répétés de mots de passe | 5 échecs, puis 5 minutes d'attente (code 429) | `app/limite_connexion.py` |
| Découverte des comptes existants | Même message et même calcul si l'email est inconnu | `app/routes/auth.py` |
| Vol du jeton par un script | Cookie `HttpOnly`, aucune copie dans `localStorage` | `app/routes/auth.py`, `login.html` |
| Requête envoyée depuis un autre site | Cookie `SameSite=strict` et jeton CSRF | `app/main.py` |
| Accès à une action interdite | Contrôle du rôle côté serveur | `require_role`, `docs/RBAC_MATRIX.md` |
| Page affichée dans un autre site | `X-Frame-Options: DENY` et CSP | `app/main.py` |
| Secret faible | L'application refuse de démarrer si `JWT_SECRET` a moins de 32 caractères | `app/security.py` |
| Fuite par les logs | Ni mot de passe, ni jeton, ni email | `app/observability.py` |
| Conteneur compromis | L'application tourne sans droits root | `Dockerfile` |

## Secrets

- Les vrais secrets sont dans `.env`, ignoré par Git et par Docker.
- Les identifiants Docker Hub sont dans GitHub Secrets.
- Si `JWT_SECRET` fuit : le remplacer dans `.env`, puis lancer `docker compose up -d`. Toutes les sessions sont alors fermées.

## Production

Mettre `APP_ENV=production` seulement derrière HTTPS. Les cookies deviennent `Secure` et l'en-tête HSTS est envoyé. En HTTP simple, la connexion ne fonctionnerait plus.

## Logs à surveiller

```bash
docker compose logs app | grep login_
```

- `login_failed` : identifiants refusés.
- `login_blocked` : trop d'essais depuis la même adresse pour le même compte.

## Sauvegarder

Depuis la racine du projet, dans Git Bash, avec les conteneurs démarrés :

```bash
bash scripts/backup_db.sh
```

Le fichier est créé dans `backup/`. Il contient les comptes et les mots de passe hachés : ne jamais le publier. Git et Docker ignorent ce dossier.

## Restaurer

```bash
bash scripts/restore_db.sh backup/edt_AAAAMMJJ_HHMMSS.sql
```

1. Le script demande de taper `RESTAURER`.
2. Les données actuelles sont remplacées par celles de la sauvegarde.
3. En cas d'erreur, rien n'est modifié.
4. Vérifier ensuite `http://localhost:8000/ready`.

Une sauvegarde faite avec l'ancien script ne se restaure que sur une base vide.

## Limites connues

- Un jeton copié avant la déconnexion reste valable jusqu'à son expiration (60 minutes par défaut).
- Un changement de mot de passe ne ferme pas les sessions déjà ouvertes.
- Le compteur d'essais est en mémoire : il repart à zéro au redémarrage et n'est pas partagé entre plusieurs serveurs.
- Un utilisateur ne peut pas changer son mot de passe lui-même : il passe par l'admin.
- La CSP autorise le JavaScript écrit dans les pages (`unsafe-inline`). Le déplacer dans des fichiers séparés permettrait de la durcir.
