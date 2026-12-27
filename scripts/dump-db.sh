#!/usr/bin/env bash
# Vollständiger Dump (Schema + Daten) einer Cloud-SQL-Datenbank – Dev, sofern
# nicht ausdrücklich anders verlangt.
#
# Zweck: Rollback-Punkt vor einem Umbau. Der Dump gehört NICHT ins Repository
# (er enthält Geschäftsdaten) – .gitignore hält backups/*.sql draussen.
#
# Voraussetzungen: gcloud angemeldet, Leserecht auf das Secret DATABASE_URL,
# pg_dump >= 15 lokal vorhanden.
#
# Aufruf (aus Google Cloud Shell oder einer angemeldeten lokalen Shell):
#   ./scripts/dump-db.sh                 # -> backups/<heute>_pre-refactor.sql
#   ./scripts/dump-db.sh mein-name       # -> backups/<heute>_mein-name.sql
#   PROJECT=inexxio-prod ./scripts/dump-db.sh vor-release   # Produktion – nur so
#
# Die Umgebung ist das Projekt (PROJECT, Vorgabe inexxio-dev); Instanz und
# Datenbank folgen aus ihm (<projekt>-db, <projekt> mit «_»), überschreibbar mit
# DB_INSTANCE und DB_NAME. Produktion gibt es nur, wenn PROJECT sie nennt.
#
# Das Skript bricht bei jedem fehlenden Baustein mit klarer Ursache ab.
# Es gibt keine Fallbacks und keinen Teil-Dump.

set -euo pipefail

PROJECT="${PROJECT:-inexxio-dev}"
DB_INSTANCE="${DB_INSTANCE:-${PROJECT}-db}"
DB_NAME="${DB_NAME:-${PROJECT//-/_}}"

LABEL="${1:-pre-refactor}"
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT_DIR="$REPO_ROOT/backups"
OUT_FILE="$OUT_DIR/$(date +%Y%m%d)_${LABEL}.sql"

# shellcheck source=scripts/lib/db.sh
source "$REPO_ROOT/scripts/lib/db.sh"

case "$PROJECT" in
  inexxio-dev|inexxio-prod) ;;
  *) fail "Unbekanntes Projekt «$PROJECT» (inexxio-dev oder inexxio-prod)." ;;
esac
echo "=== Umgebung: $PROJECT · $DB_INSTANCE · $DB_NAME ==="

command -v pg_dump >/dev/null || fail "pg_dump nicht gefunden (postgresql-client installieren)."

echo "=== Verbinden (Secret Manager, Cloud SQL Auth Proxy) ==="
trap db_disconnect EXIT
db_connect "$PROJECT" 5433 "$DB_INSTANCE" "$DB_NAME"

mkdir -p "$OUT_DIR"
echo "=== Dump nach $OUT_FILE ==="
PGPASSWORD="$DB_PASSWORD" pg_dump \
  -h 127.0.0.1 -p 5433 -U "$DB_USER" -d "$DB_NAME" \
  --format=plain --no-owner --no-privileges \
  --file="$OUT_FILE" \
  || fail "pg_dump fehlgeschlagen. Unvollständige Datei bitte löschen: $OUT_FILE"

echo "=== Fertig ==="
echo "Datei:      $OUT_FILE"
echo "Groesse:    $(du -h "$OUT_FILE" | cut -f1)"
echo "Alembic:    $(PGPASSWORD="$DB_PASSWORD" psql -h 127.0.0.1 -p 5433 -U "$DB_USER" -d "$DB_NAME" -tAc 'SELECT version_num FROM alembic_version')"
echo "Zurueckspielen: psql ... -f $OUT_FILE  (in eine LEERE Datenbank)"
