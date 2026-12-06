"""Der Inhalt je Stück eines Artikels (``articles.content``): eine Rolle Kordel mit 50'000 mm, eine
Schachtel mit 1'000 Schrauben. Im Lager liegt das Stück, in der Stückliste steht die Menge; der
Verbrauch entnimmt sie, der Rest ist eine Ableitung aus dem Log. Leer = gewöhnliches Teil.
Bauplan «Material mit Inhalt», Inhaber 03.12.2026.

Revision ID: 194
Revises: 193
"""

from alembic import op

revision = "194"
down_revision = "193"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE articles ADD COLUMN content NUMERIC(14, 3)")


def downgrade() -> None:
    op.execute("ALTER TABLE articles DROP COLUMN IF EXISTS content")
