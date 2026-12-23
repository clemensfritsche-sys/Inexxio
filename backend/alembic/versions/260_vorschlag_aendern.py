"""Ein Vorschlag lässt sich ändern; «wartet auf» gibt es nicht mehr.

``handgriff.changed`` trägt die neue Fassung eines Vorschlags: der Index liest die jüngste. Offene Vorschläge, die auf
einen anderen warteten (``depends`` oder ein Platzhalter ``$handgriff``), kann niemand mehr übernehmen – sie werden
weggelegt (Inhaber 23.12.2026: keine Rückwärtskompatibilität für die KI).

Revision ID: 260
Revises: 259
"""

from alembic import op

revision = "260"
down_revision = "259"
branch_labels = None
depends_on = None

INDEX = ("CREATE INDEX ix_log_handgriff_changed ON log (((payload ->> 'handgriff')::bigint), id) "
         "WHERE event = 'handgriff.changed'")
# Als Schleife: die Funktion des Logs schreibt der Start – auf einer leeren Datenbank gibt es sie hier noch nicht.
DROP = """
DO $do$
DECLARE h record;
BEGIN
  FOR h IN SELECT l.id, l.object_id FROM log l
            WHERE l.event = 'handgriff'
              AND (coalesce(l.payload -> 'depends', '[]'::jsonb) <> '[]'::jsonb OR l.payload::text LIKE '%$handgriff%')
              AND NOT EXISTS (SELECT 1 FROM log x WHERE x.event IN ('handgriff.done', 'handgriff.dropped')
                                 AND (x.payload ->> 'handgriff')::bigint = l.id) LOOP
    PERFORM log_event('handgriff.dropped', h.object_id, jsonb_build_object('handgriff', h.id, 'by', 'ai'));
  END LOOP;
END;
$do$;
"""


def upgrade() -> None:
    op.execute(INDEX)
    op.execute(DROP)


def downgrade() -> None:
    op.execute("DROP INDEX ix_log_handgriff_changed")
