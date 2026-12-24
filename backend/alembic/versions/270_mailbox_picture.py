"""``mailboxes.picture`` fällt (Zwei-Deploy-Regel, zweiter Schritt).

Das Bild der Unterschrift ist fest; seit Migration 261 kennt kein Modell die Spalte, auch nicht der Stand der Produktion.
Der Log-Trigger liest die Zeile, wie sie ist.

Revision ID: 270
Revises: 269
"""

from alembic import op

revision = "270"
down_revision = "269"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE mailboxes DROP COLUMN picture")


def downgrade() -> None:
    """Die Spalte kommt leer zurück."""
    op.execute("ALTER TABLE mailboxes ADD COLUMN picture text")
