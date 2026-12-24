"""Das Wissen der KI hält nur noch Notizen und Dokumente – die Zahlen erledigter Vorschläge gehen weg.

``ai_memory`` ist eine Ableitung: gelöscht wird nichts, was jemand eingegeben hat; der Vorschlag selbst bleibt im Log.

Revision ID: 268
Revises: 265
"""

from alembic import op

revision = "268"
down_revision = "265"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DELETE FROM ai_memory WHERE kind = 'handgriff'")


def downgrade() -> None:
    """Die Zahlen entstünden im Takt neu."""
