"""Die Spalte ``documents.replaced_by_id`` fällt (Zwei-Deploy-Regel, entmappt mit d8f4696d):
eine abgelöste Fassung hängt als gewöhnliche Referenz am neuen Dokument.

Revision ID: 198
Revises: 197
"""

from alembic import op

revision = "198"
down_revision = "197"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE documents DROP COLUMN IF EXISTS replaced_by_id")


def downgrade() -> None:
    op.execute("ALTER TABLE documents ADD COLUMN replaced_by_id bigint")
