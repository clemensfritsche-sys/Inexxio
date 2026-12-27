#!/usr/bin/env bash
# ►►► Dev auf den Inhalt der Produktion bringen – die Produktion wird dabei nur gelesen. ◄◄◄
#
# Danach steht auf Dev dasselbe wie in der Produktion: dieselben Nummern, Dokumente, Aufgaben, derselbe Verlauf.
# Eigen behält Dev nur, womit man sich anmeldet und schreibt (scripts/dev-keep.sql · dev-adapt.sql): E-Mail, Anmeldung
# und Passkeys des Personals, die Postfächer, die Kontakt-E-Mail der Gesellschaft. Alles andere auf Dev ist weg.
#
# Aufruf in der Google Cloud Shell: der eine Befehl in infra/README.md, «Werkzeuge».
#
# Der Ablauf: Rechte prüfen → Dev sichern → Dateien kopieren → Datenbank ersetzen (EINE Transaktion: ganz oder gar
# nicht) → Dev neu starten und prüfen. Scheitert ein Schritt, bricht es ab; Dev bleibt dann, wie es war.

set -euo pipefail

FROM=inexxio-prod
TO=inexxio-dev
SERVICE=inexxio-backend-dev
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=scripts/lib/db.sh
source "$HERE/lib/db.sh"

command -v pg_dump >/dev/null || fail "pg_dump nicht gefunden (postgresql-client installieren)."

echo "Dev ($TO) wird durch den Inhalt der Produktion ersetzt. Was nur auf Dev steht, ist danach weg."
echo "Die Produktion wird nur gelesen."
read -r -p "Weiter? Tippe «dev ersetzen»: " answer
[ "$answer" = "dev ersetzen" ] || fail "Nicht bestätigt – nichts geschehen."

# Der Abzug trägt Löhne und Personalangaben: nur für mich lesbar, am Schluss immer gelöscht.
umask 077
WORK="$(mktemp -d)"
trap 'db_disconnect; rm -rf "$WORK"' EXIT

echo "=== 1/6 Verbinden ==="
db_connect "$FROM" 5434 "$FROM-db" inexxio_prod;  FROM_PW="$DB_PASSWORD"
db_connect "$TO"   5435 "$TO-db"   inexxio_dev;   TO_PW="$DB_PASSWORD"
from() { PGPASSWORD="$FROM_PW" PGOPTIONS='-c default_transaction_read_only=on' "$@" -h 127.0.0.1 -p 5434 -U "$DB_USER" -d inexxio_prod; }
to()   { PGPASSWORD="$TO_PW" "$@" -h 127.0.0.1 -p 5435 -U "$DB_USER" -d inexxio_dev; }

echo "=== 2/6 Dev sichern ==="
gcloud sql backups create --instance "$TO-db" --project "$TO" --description "vor copy-prod-to-dev" \
  || fail "Die Sicherung von Dev ging nicht – nichts verändert."

echo "=== 3/6 Produktion lesen ==="
from pg_dump --format=plain --no-owner --no-privileges --file="$WORK/prod.sql" \
  || fail "pg_dump der Produktion fehlgeschlagen – nichts verändert."
grep -q '^-- PostgreSQL database dump complete' "$WORK/prod.sql" || fail "Der Abzug ist unvollständig – nichts verändert."
# Zwei Zeilen, die das Einspielen ohne Not anhalten: eine Einstellung neuerer pg_dump, Kommentare an Erweiterung und Schema.
sed -i -E '/^SET transaction_timeout = 0;$/d; /^COMMENT ON (EXTENSION|SCHEMA) [a-z]+ IS .*;$/d' "$WORK/prod.sql"

echo "=== 4/6 Dateien kopieren (es kommt nur dazu, gelöscht wird nichts) ==="
gcloud storage rsync --recursive "gs://$FROM-files" "gs://$TO-files" \
  || fail "Die Dateien liessen sich nicht kopieren – die Datenbank von Dev ist unverändert."

echo "=== 5/6 Datenbank von Dev ersetzen (ganz oder gar nicht) ==="
to psql -X -q -v ON_ERROR_STOP=1 --single-transaction -o /dev/null \
  -c "SET LOCAL lock_timeout = '60s'" -c "SET LOCAL client_min_messages = warning" \
  -f "$HERE/dev-keep.sql" -f "$HERE/reset-dev-db.sql" -f "$WORK/prod.sql" -f "$HERE/dev-adapt.sql" \
  || fail "Das Einspielen ging nicht – Dev steht unverändert da. Den Fehler oben melden."

echo "=== 6/6 Dev neu starten und prüfen ==="
gcloud run services update "$SERVICE" --region "$REGION" --project "$TO" --update-labels="copied=$(date +%s)" --quiet
"$HERE/check-schema.sh" "$TO" "$SERVICE" "$REGION"

for what in user_profiles documents messages objects; do
  printf '%-15s Produktion %6s  Dev %6s\n' "$what" "$(from psql -X -tAc "SELECT count(*) FROM $what")" "$(to psql -X -tAc "SELECT count(*) FROM $what")"
done
echo
echo "FERTIG. Dev trägt jetzt den Inhalt der Produktion."
echo "Claude neu verbinden: claude.ai → Einstellungen → Connectors → INEXXIO-DEV (die Personen haben neue Nummern)."
