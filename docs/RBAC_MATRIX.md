# Matrice des droits (RBAC) — SheCodes EDT

## Rôles

| Rôle | Description |
|---|---|
| `etudiant` | Consulte son emploi du temps (son groupe) |
| `enseignant` | Consulte son EDT, déclare ses indisponibilités/vœux |
| `scolarite` | Crée/modifie/publie les EDT |
| `responsable_departement` | Valide les versions d'EDT |
| `admin` | Administre l'application, accède aux métriques |

## Matrice

| Ressource / Action | etudiant | enseignant | scolarite | responsable | admin |
|---|---|---|---|---|---|
| Voir son propre EDT | ✅ | ✅ | ✅ | ✅ | ✅ |
| Voir l'EDT d'un autre groupe | ❌ | ❌ | ✅ | ✅ | ✅ |
| Créer/modifier une séance | ❌ | ❌ | ✅ | ❌ | ✅ |
| Déclarer une indisponibilité | ❌ | ✅ (soi-même) | ❌ | ❌ | ✅ |
| Valider une version d'EDT | ❌ | ❌ | ❌ | ✅ | ✅ |
| Publier une version d'EDT | ❌ | ❌ | ✅ | ❌ | ✅ |
| Voir `/metrics` | ❌ | ❌ | ❌ | ❌ | ✅ |
| Voir `/auth/admin-check` | ❌ | ❌ | ❌ | ❌ | ✅ |

## Règles

- Le rôle provient **exclusivement du token JWT** (jamais d'un paramètre de requête ou du frontend).
- `require_role(...)` est appliqué sur chaque route métier.
- Les étudiants ne voient que les séances de leur `groupe_id`.
- Les enseignants ne déclarent que leurs propres indisponibilités (`enseignant_id` issu du token).
- Les mutations par cookie sont protégées par CSRF (`X-CSRF-Token`).