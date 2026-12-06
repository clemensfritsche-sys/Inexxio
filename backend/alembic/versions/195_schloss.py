"""**Das Schloss** an Dokument und Nachricht: wer es sehen darf (``viewers``, Objektnummern von
Personal). Leer = offen wie bisher; der Admin sieht immer alles. Inhaber 05.12.2026
(``docs/aenderungsakte.md``, ersetzt Regel 9 «kein vertraulich-Schalter»).

Revision ID: 195
Revises: 194
"""

from alembic import op

revision = "195"
down_revision = "194"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE documents ADD COLUMN viewers BIGINT[]")
    op.execute("ALTER TABLE messages ADD COLUMN viewers BIGINT[]")


def downgrade() -> None:
    op.execute("ALTER TABLE messages DROP COLUMN IF EXISTS viewers")
    op.execute("ALTER TABLE documents DROP COLUMN IF EXISTS viewers")
