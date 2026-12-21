"""E6-3 «Belastungen aus der Bankdatei» (Bau-Soll ``docs/konzept/neubau/e5b-e6-ausland-ausgaben.md`` §4.4, L16).

* ``money_events.pay_reference`` – die Zahlungsreferenz der Lieferantenrechnung (QR-Referenz, 27 Ziffern, oder
  Creditor Reference ``RF…``), kompakt gespeichert (``domain/pay_reference``); nur an ``supplier_invoice``
  (Check ``ck_money_events_pay_reference``).
* Index ``ix_money_events_pay_reference`` (Gesellschaft, Referenz) – **nicht eindeutig**: dieselbe Referenz kann ein
  Lieferant zweimal schicken; die Bankdatei ordnet dann nicht zu («von Hand»).
* Keine Datenänderung (die Lieferantenrechnungen aus E6-1/E6-2 haben keine Referenz).

Revision ID: 231
Revises: 230
"""

from alembic import op

revision = "231"
down_revision = "230"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE money_events ADD COLUMN IF NOT EXISTS pay_reference varchar(35);
ALTER TABLE money_events DROP CONSTRAINT IF EXISTS ck_money_events_pay_reference;
ALTER TABLE money_events ADD CONSTRAINT ck_money_events_pay_reference
  CHECK (pay_reference IS NULL OR kind = 'supplier_invoice');
CREATE INDEX IF NOT EXISTS ix_money_events_pay_reference ON money_events (company_object_id, pay_reference)
  WHERE pay_reference IS NOT NULL;
""")


def downgrade() -> None:
    raise RuntimeError("231 wird nicht zurückgenommen – eine neue Migration korrigiert.")
