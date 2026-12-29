# API de sécurité et d'observabilité

| Méthode | URL | Usage | Accès |
| --- | --- | --- | --- |
| POST | `/auth/login` | Connexion (`username` = email, `password`) | Public |
| GET | `/auth/me` | Profil du compte connecté | Connecté |
| GET | `/auth/admin-check` | Démonstration du contrôle de rôle | Admin |
| GET | `/auth/logout` | Efface le cookie de session du navigateur | Public |
| GET | `/health` | Le serveur HTTP fonctionne | Public |
| GET | `/ready` | La base répond à `SELECT 1` | Public |
| GET | `/metrics` | Durée de fonctionnement et nombre de réponses par code HTTP | Admin |

`POST /auth/login` reçoit un formulaire `application/x-www-form-urlencoded`. En cas de succès, il renvoie un jeton `Bearer` pour les clients API et pose un cookie `HttpOnly` pour l'interface web. Le mot de passe et le jeton ne sont jamais écrits dans les logs. En production, `APP_ENV=production` active l'attribut `Secure` du cookie : utiliser HTTPS.

Exemples de codes : `401` identifiants ou jeton invalides, `403` rôle insuffisant, `503` base indisponible sur `/ready`.

Le compteur de `/metrics` est gardé en mémoire : il repart à zéro au redémarrage. Il satisfait une première démonstration d'observabilité ; un système de métriques persistant reste à intégrer ensuite.

## Protection CSRF

Les mutations (`POST`, `PUT`, `PATCH`, `DELETE`) authentifiées par cookie doivent inclure le header `X-CSRF-Token` avec la valeur du cookie `csrf_token`. Les routes `/auth/*` en sont exemptées (login/logout).