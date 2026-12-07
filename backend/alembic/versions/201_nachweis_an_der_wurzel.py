"""Der Nachweis einer Absenz ist nur das Dokument im Feld ``time.proof`` – die Referenz zeigt
auf die **Wurzel der Ersatzkette** (``time:<Id der ersten Zeile>``).

Bisher zeigte sie auf die Absenz, die beim Nachreichen galt; das Nachreichen schrieb die Absenz
neu (mit ``proof_url``), «Ende ändern» ebenso. Abgeleitet wird «Nachweis da» jetzt aus der
Referenz an der Wurzel – also zieht diese Migration jede bestehende einmal dorthin. Die Spalte
``time_entries.proof_url`` bleibt nach der Zwei-Deploy-Regel noch stehen (ohne Mapping).

Revision ID: 201
Revises: 200
"""

from alembic import op

revision = "201"
down_revision = "200"
branch_labels = None
depends_on = None

_SQL = """
WITH RECURSIVE up AS (
    SELECT r.id AS ref_id, e.id AS cur, e.replaces_id
    FROM document_refs r
    JOIN time_entries e ON r.part = 'time:' || e.id::text
    WHERE r.field = 'time.proof'
  UNION ALL
    SELECT up.ref_id, e.id, e.replaces_id
    FROM up JOIN time_entries e ON e.id = up.replaces_id
)
UPDATE document_refs SET part = 'time:' || up.cur::text
FROM up
WHERE up.ref_id = document_refs.id AND up.replaces_id IS NULL
  AND document_refs.part <> 'time:' || up.cur::text
"""


def upgrade() -> None:
    op.execute(_SQL)


def downgrade() -> None:
    """Welche Fassung beim Nachreichen galt, ist nicht gespeichert – die Wurzel bleibt."""
