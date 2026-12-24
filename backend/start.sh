#!/bin/bash
# ►►► **Erst die Datenbank, dann der Dienst – scheitert die Migration, startet er nicht.** ◄◄◄
#
# Cloud Run schaltet den Verkehr nur auf eine Revision, die startet: bricht dieser Start ab,
# bleibt die vorige Revision live, und der Deploy wird rot (scripts/check-schema.sh). Eine
# Revision, die gegen ein halb migriertes Schema läuft, gibt es damit nicht.
#
# Einzige Ausnahme: **die Datenbank ist neuer als dieser Code** («Can't locate revision») –
# das ist eine ältere Revision, die nach einem Rollback oder während eines Rollouts startet.
# Sie darf laufen; das Schema ist eines, das ihr Nachfolger schon kennt.

# Braucht gerade jemand eine Tabelle, die eine Migration ändern will, gibt sie nach kurzer Zeit nach (``alembic/env.py``,
# ``lock_timeout``) – das laufende ERP steht nie still. Dann ist nichts geschehen, und es folgt ein neuer Versuch;
# erst wenn die Tabelle über alle Versuche (rund eine halbe Minute – Cloud Run gibt dem ganzen Start vier Minuten) nicht frei wird, startet er nicht.

echo "=== Inexxio Backend Startup ==="

MIGRATION_LOG=/tmp/migration.log

echo "Running Alembic migrations..."
for LEFT in $(seq 9 -1 0); do
    alembic upgrade head > "$MIGRATION_LOG" 2>&1
    ALEMBIC_EXIT=$?
    cat "$MIGRATION_LOG"
    if [ $ALEMBIC_EXIT -eq 0 ] || [ "$LEFT" -eq 0 ] || ! grep -qE "LockNotAvailable|DeadlockDetected" "$MIGRATION_LOG"; then
        break
    fi
    echo "Eine Tabelle ist gerade gesperrt – neuer Versuch (noch $LEFT)."
    sleep 2
done

if [ $ALEMBIC_EXIT -ne 0 ]; then
    if grep -q "Can.t locate revision" "$MIGRATION_LOG"; then
        echo "!!! Die Datenbank steht auf einer neueren Revision als dieser Code – gestartet wird"
        echo "!!! trotzdem (Rollback oder Rollout). Gilt das länger, ist der Deploy zu prüfen."
    else
        echo "!!! Alembic migration failed (exit $ALEMBIC_EXIT) – der Dienst startet NICHT."
        exit 1
    fi
fi

WORKERS="${WEB_WORKERS:-2}"
echo "Starting uvicorn on port 8080 with $WORKERS workers..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8080 --workers "$WORKERS"
