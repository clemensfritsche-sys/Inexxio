"""Lieferantenrechnung gegenbuchen und neu buchen; der Vorlauf einer Frist am Papier (Inhaber 31.12.2026).

* ``ck_money_events_booking_no`` – auch eine Lieferantenrechnung trägt nach ihrer Gegenbuchung eine zweite Buchung
  desselben Papiers (wie die Einfuhr seit Migration 246). Bestehende Zeilen ändern sich nicht.
* ``documents.lead_days`` – so viele Tage vor «gültig bis» erinnert das ERP; leer = wie bisher (der Vorlauf des Artikels,
  sonst 30). Eine neue, leere Spalte.

Revision ID: 299
Revises: 297
"""

from alembic import op

revision = "299"
down_revision = "297"
branch_labels = None
depends_on = None


def _again(kinds: str) -> str:
    return f"""
ALTER TABLE money_events DROP CONSTRAINT IF EXISTS ck_money_events_booking_no;
ALTER TABLE money_events ADD CONSTRAINT ck_money_events_booking_no
  CHECK (booking_no = 1 OR (booking_no > 1 AND kind IN ({kinds})));
"""


def upgrade() -> None:
    op.execute(_again("'supplier_invoice', 'import', 'takeover', 'expenses'") + """
ALTER TABLE documents ADD COLUMN IF NOT EXISTS lead_days integer;
ALTER TABLE documents DROP CONSTRAINT IF EXISTS ck_documents_lead_days;
ALTER TABLE documents ADD CONSTRAINT ck_documents_lead_days CHECK (lead_days IS NULL OR lead_days BETWEEN 0 AND 365);
""")


def downgrade() -> None:
    # Gibt es schon eine zweite Buchung einer Lieferantenrechnung, weist die Datenbank das ab – richtig so.
    op.execute(_again("'import', 'takeover', 'expenses'") + """
ALTER TABLE documents DROP CONSTRAINT IF EXISTS ck_documents_lead_days;
ALTER TABLE documents DROP COLUMN IF EXISTS lead_days;
""")
