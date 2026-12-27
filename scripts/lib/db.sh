# Verbindung zu einer Cloud-SQL-Datenbank über den Auth Proxy – die EINE Stelle (dump-db.sh, copy-prod-to-dev.sh).
# Eingebunden mit `source`; bricht bei jedem fehlenden Baustein mit klarer Ursache ab.

REGION="${REGION:-europe-west6}"
DB_USER="${DB_USER:-backend}"
PROXY_PIDS=()

fail() { echo "ABBRUCH: $*" >&2; exit 1; }

db_disconnect() { for pid in "${PROXY_PIDS[@]}"; do kill "$pid" 2>/dev/null || true; done; }

# db_connect PROJEKT PORT INSTANZ DATENBANK → setzt DB_PASSWORD; danach ist die Datenbank unter 127.0.0.1:PORT erreichbar.
db_connect() {
  local project="$1" port="$2" instance="$3" name="$4" url proxy
  command -v gcloud >/dev/null || fail "gcloud nicht gefunden. Ohne gcloud gibt es keinen Zugang zum Secret und keinen Proxy."
  command -v psql >/dev/null || fail "psql nicht gefunden (postgresql-client installieren)."
  url="$(gcloud secrets versions access latest --secret=DATABASE_URL --project "$project")" \
    || fail "Secret DATABASE_URL nicht lesbar (Projekt $project). Rechte prüfen."
  # Passwort steht zwischen '://<user>:' und dem letzten '@'. Kein Raten: passt das
  # Muster nicht, bricht das Skript ab, statt mit einem falschen Passwort weiterzulaufen.
  DB_PASSWORD="$(printf '%s' "$url" | sed -nE 's#^[^:]+://[^:]+:(.*)@[^@]*$#\1#p')"
  [ -n "$DB_PASSWORD" ] || fail "Passwort liess sich aus DATABASE_URL nicht lesen. Format unerwartet."
  # Der Proxy v2 (`cloud-sql-proxy`) – in der Cloud Shell vorhanden, sonst einmal geholt.
  proxy="$(command -v cloud-sql-proxy || true)"
  if [ -z "$proxy" ]; then
    proxy=/tmp/cloud-sql-proxy
    [ -x "$proxy" ] || { curl -fsSL https://storage.googleapis.com/cloud-sql-connectors/cloud-sql-proxy/v2.14.0/cloud-sql-proxy.linux.amd64 \
      -o "$proxy" && chmod +x "$proxy"; } || fail "Cloud SQL Proxy nicht herunterladbar."
  fi
  "$proxy" "${project}:${REGION}:${instance}" --port "$port" >"/tmp/cloud-sql-proxy-$port.log" 2>&1 &
  PROXY_PIDS+=("$!")
  for _ in $(seq 1 20); do
    PGPASSWORD="$DB_PASSWORD" psql -h 127.0.0.1 -p "$port" -U "$DB_USER" -d "$name" -c 'SELECT 1' >/dev/null 2>&1 && return 0
    sleep 1
  done
  fail "Keine Verbindung über den Proxy zu ${project}:${REGION}:${instance}/${name} (/tmp/cloud-sql-proxy-$port.log)."
}
