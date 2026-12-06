"""Der **Wert für den Zoll** je Position (T3 Nr. 34): eine Ware ohne Preis, die ins Ausland geht,
braucht einen Wert – auf der Rechnung und auf der Proforma-Rechnung.

Revision ID: 200
Revises: 199
"""

from alembic import op

revision = "200"
down_revision = "199"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE voucher_lines ADD COLUMN customs_value numeric(18, 4)")


def downgrade() -> None:
    op.execute("ALTER TABLE voucher_lines DROP COLUMN IF EXISTS customs_value")
