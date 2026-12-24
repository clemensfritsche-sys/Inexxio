"""Die Sprache der Papiere am Beleg (``vouchers.language``) – bestehende bleiben deutsch.

Revision ID: 272
Revises: 271
"""

from alembic import op

revision = "272"
down_revision = "271"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE vouchers ADD COLUMN language varchar(2) NOT NULL DEFAULT 'de' "
               "CONSTRAINT vouchers_language_check CHECK (language IN ('de', 'fr', 'en', 'it'))")


def downgrade() -> None:
    op.execute("ALTER TABLE vouchers DROP COLUMN language")
