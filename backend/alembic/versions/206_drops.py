"""**Vorgemerkte Drops** (Zwei-Deploy-Regel, ``docs/backlog.md``): Spalten, deren Mapping schon in
einem Deploy davor fiel – auf Staging und in Produktion.

* ``task_focus.handed_key`` – «Abgeben» gibt es nicht mehr (Inhaber 06.12.2026).
* ``time_entries.proof_url`` – der Nachweis einer Absenz ist das Dokument im Feld ``time.proof``.
* ``vouchers.stage`` – die Stufe ist abgeleitet (``Voucher.stage``, Migration 202).

``document_links`` bleibt, bis Produktion Migration 205 hat (dann ihr eigener Drop).

Revision ID: 206
Revises: 205
"""

from alembic import op

revision = "206"
down_revision = "205"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE task_focus DROP COLUMN IF EXISTS handed_key")
    op.execute("ALTER TABLE time_entries DROP COLUMN IF EXISTS proof_url")
    op.execute("ALTER TABLE vouchers DROP COLUMN IF EXISTS stage")


def downgrade() -> None:
    raise RuntimeError("206 lässt sich nicht zurückdrehen – die Spalten liest niemand mehr.")
