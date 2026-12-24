"""Die Stücke der Aufnahmen gehen weg – ein Diktat wird jetzt live Text und nie gespeichert.

Geleert wird sofort: niemand räumt hier mehr auf, und Ton soll nicht liegen bleiben. Die Tabelle selbst fällt im
nächsten Deploy (Zwei-Deploy-Regel; ``PENDING_DROP_TABLES``, ``docs/backlog.md``) – die Fassung davor läuft während
des Rollouts noch.

Revision ID: 262
Revises: 261
"""

from alembic import op

revision = "262"
down_revision = "261"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DELETE FROM recording_chunks")


def downgrade() -> None:
    """Gelöschter Ton kommt nicht zurück."""
