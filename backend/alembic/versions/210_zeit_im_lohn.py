"""Lohn 2b «Zeit im Lohn»: der Unfalltag an der Absenz.

* ``time_entries.event_day`` – bei einer Absenz «Unfall» der Tag des Unfalls (Soll d2b B9, §1.2):
  ein Unfall am Samstag beginnt als Absenz erst am Montag, die Wartetage zählen ab dem Unfalltag.
  Pflicht für jede neue Absenz «Unfall», sonst leer (``services/timekeeping._event_problem``).

Die Art einer Buchung (Übertrag · Auszahlung · Korrektur) steht in der bestehenden Spalte ``art``
(``domain/timekeeping.BOOKING_ARTS``) – keine neue Spalte. Bestehende Einträge bleiben, wie sie sind
(die Tabelle ist append-only).

Revision ID: 210
Revises: 209
"""

from alembic import op

revision = "210"
down_revision = "209"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE time_entries ADD COLUMN IF NOT EXISTS event_day date")


def downgrade() -> None:
    op.execute("ALTER TABLE time_entries DROP COLUMN IF EXISTS event_day")
