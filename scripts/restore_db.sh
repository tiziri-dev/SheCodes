#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 || ! -f "$1" ]]; then
  echo "Usage : ./scripts/restore_db.sh backup/edt_YYYYMMDD_HHMMSS.sql" >&2
  exit 2
fi

# À utiliser sur une base de démonstration vide.
docker compose exec -T db sh -c 'exec psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" "$POSTGRES_DB"' < "$1"
echo "Restauration terminée : $1"