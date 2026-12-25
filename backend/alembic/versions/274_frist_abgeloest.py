"""An Person und Firma zählt jedes Papier mit «gültig bis» einzeln – was schon abgelaufen und verdeckt ist, bleibt still.

Bis hierhin verdeckte dort das länger gültige Papier derselben Art das ältere von selbst. Damit beim Umstellen keine alten
Aufgaben auftauchen, bekommt jedes Papier, das heute verdeckt UND abgelaufen ist, einmal «Abgelöst durch …» (das Ereignis
``deadline.dropped`` mit ``by``). Ein verdecktes, das noch gilt, meldet sich: das ist der Fehler, der behoben wird (zwei
Policen sind zwei Fristen). Stücke bleiben unberührt.

Revision ID: 274
Revises: 273
"""

from alembic import op

revision = "274"
down_revision = "273"
branch_labels = None
depends_on = None

# Als Schleife: die Funktion des Logs schreibt der Start – auf einer leeren Datenbank gibt es sie hier noch nicht.
DROP = """
DO $do$
DECLARE h record;
BEGIN
  FOR h IN
    WITH held AS (
      SELECT DISTINCT r.object_id AS thing, d.object_id AS document, d.art, d.valid_until
        FROM documents d JOIN document_refs r ON r.document_id = d.id AND r.is_active
        JOIN objects o ON o.object_id = r.object_id AND o.object_type IN ('user', 'organization')
       WHERE d.valid_until IS NOT NULL AND d.deleted_at IS NULL
    ), ranked AS (
      SELECT held.*, first_value(document) OVER (PARTITION BY thing, art ORDER BY valid_until DESC, document DESC) AS newest
        FROM held
    )
    SELECT thing, document, valid_until, newest FROM ranked
     WHERE document <> newest AND valid_until < (now() AT TIME ZONE 'Europe/Zurich')::date
       AND NOT EXISTS (SELECT 1 FROM log l WHERE l.event = 'deadline.dropped' AND l.object_id = ranked.thing
                          AND l.payload ->> 'document' = ranked.document::text
                          AND l.payload ->> 'until' = ranked.valid_until::text)
  LOOP
    PERFORM log_event('deadline.dropped', h.thing, jsonb_build_object('document', h.document, 'until', h.valid_until,
                      'by', h.newest, 'reason', 'Beim Umstellen: schon abgelöst'));
  END LOOP;
END;
$do$;
"""


def upgrade() -> None:
    op.execute(DROP)


def downgrade() -> None:
    pass                                # im Log bleibt, was geschah
