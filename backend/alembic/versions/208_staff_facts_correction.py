"""Personalangaben: **Berichtigung** ↔ **ab Stichtag geändert** (Lohn D1, Befund 7).

``staff_facts.correction`` – die Zeile berichtigt ihre Vorgängerin (die galt nie so) statt sie ab
einem Stichtag abzulösen. Ein leerer Wert (``{}``) heisst «gibt es nicht» (ein entferntes Kind).
Bestehende Zeilen sind Änderungen (``false``) – so lasen sie sich bisher.

Revision ID: 208
Revises: 207
"""

from alembic import op

revision = "208"
down_revision = "207"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE staff_facts ADD COLUMN IF NOT EXISTS correction boolean NOT NULL "
               "DEFAULT false")


def downgrade() -> None:
    op.execute("ALTER TABLE staff_facts DROP COLUMN IF EXISTS correction")
