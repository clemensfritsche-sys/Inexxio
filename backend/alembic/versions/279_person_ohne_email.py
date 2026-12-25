"""``user_profiles.email`` darf leer sein: eine Person, die das Büro ohne E-Mail anlegt.

Leer heisst ``NULL`` (nie ein leerer Text, nie eine Platzhalter-Adresse); die Eindeutigkeit bleibt und lässt mehrere
``NULL`` zu. Keine Zeile ändert sich. Zurück geht es nur, solange keine Person ohne E-Mail besteht.

Revision ID: 279
Revises: 278
"""

from alembic import op

revision = "279"
down_revision = "278"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE user_profiles ALTER COLUMN email DROP NOT NULL")


def downgrade() -> None:
    op.execute("ALTER TABLE user_profiles ALTER COLUMN email SET NOT NULL")
