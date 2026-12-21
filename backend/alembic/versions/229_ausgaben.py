"""E6-1 «Lieferantenrechnung» (Bau-Soll ``docs/konzept/neubau/e5b-e6-ausland-ausgaben.md`` §4, §6).

* ``vouchers``: ein Beleg ``in`` hängt immer an einem Auftrag (``ck_vouchers_in_order``); an der Gesellschaft je
  Lieferant und Kostenart genau ein Beleg (``uq_vouchers_company_party_kind``).
* ``voucher_lines.kind`` dazu ``cost`` («Kosten» – nur an einer Lieferantenrechnung).
* ``money_events.due_on`` – die Fälligkeit einer Lieferantenrechnung (Pflicht); jede Lieferantenrechnung trägt
  ihr Dokument, die Nummer des Lieferanten und die Fälligkeit (``ck_money_events_bill``), die Nummer eindeutig je
  Gesellschaft und Lieferant (``uq_money_events_supplier_number``).
* Keine Datenänderung: es gibt noch keinen Beleg ``out`` und keine Lieferantenrechnung.

Revision ID: 229
Revises: 228
"""

from alembic import op

revision = "229"
down_revision = "228"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE vouchers DROP CONSTRAINT IF EXISTS ck_vouchers_in_order;
ALTER TABLE vouchers ADD CONSTRAINT ck_vouchers_in_order CHECK (direction = 'out' OR order_id IS NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS uq_vouchers_company_party_kind
  ON vouchers (company_object_id, party_object_id, cost_kind) WHERE order_id IS NULL;

ALTER TABLE voucher_lines DROP CONSTRAINT IF EXISTS voucher_lines_kind_check;
ALTER TABLE voucher_lines ADD CONSTRAINT voucher_lines_kind_check
  CHECK (kind IN ('service', 'goods', 'work', 'cost'));

ALTER TABLE money_events ADD COLUMN IF NOT EXISTS due_on date;
ALTER TABLE money_events DROP CONSTRAINT IF EXISTS ck_money_events_bill;
ALTER TABLE money_events ADD CONSTRAINT ck_money_events_bill
  CHECK (kind NOT IN ('supplier_invoice', 'import')
         OR (document_id IS NOT NULL AND supplier_number IS NOT NULL AND due_on IS NOT NULL));
CREATE UNIQUE INDEX IF NOT EXISTS uq_money_events_supplier_number
  ON money_events (company_object_id, party_object_id, supplier_number)
  WHERE kind IN ('supplier_invoice', 'import');
""")


def downgrade() -> None:
    raise RuntimeError("229 wird nicht zurückgenommen – eine neue Migration korrigiert.")
