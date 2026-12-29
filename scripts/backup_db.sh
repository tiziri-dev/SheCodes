#!/usr/bin/env bash
set -euo pipefail

# À lancer depuis la racine du dépôt ; les variables sont lues dans le conteneur.
mkdir -p backup
backup_file="backup/edt_$(date +%Y%m%d_%H%M%S).sql"
docker compose exec -T db sh -c 'exec pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > "$backup_file"
echo "Sauvegarde créée : $backup_file"