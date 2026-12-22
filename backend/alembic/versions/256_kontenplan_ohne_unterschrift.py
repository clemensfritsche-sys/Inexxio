"""Der Kontenplan braucht keine Unterschrift mehr (Inhaber 22.12.2026).

* ``ledger_closings.document_id`` zeigte auf das unterschriebene Papier. Das Modell kennt die Spalte nicht mehr; sie darf leer
  sein, bis sie im nächsten Release fällt (Zwei-Deploy-Regel, erster Schritt).
* Ein schon erstelltes Papier bleibt ein gewöhnliches Dokument an der Gesellschaft: seine Referenz ist kein Pflichtfeld mehr.

Revision ID: 256
Revises: 255
"""

from alembic import op

revision = "256"
down_revision = "255"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE ledger_closings ALTER COLUMN document_id DROP NOT NULL")
    op.execute("DROP INDEX IF EXISTS ix_ledger_closings_document")
    op.execute("UPDATE document_refs SET field = NULL WHERE field = 'books.plan'")


def downgrade() -> None:
    raise RuntimeError("256 lässt sich nicht zurückdrehen – Rückfall ist die Revision davor.")
