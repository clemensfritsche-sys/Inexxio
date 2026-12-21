"""E7 «Lohn als Geldereignis» (Bauplan E7, R69, Tor T11).

* ``company_settings.pay_checker_object_id`` – **wer eine Zahlungsdatei als zweite Person freigibt** (eine Person,
  gesetzt nur vom Admin, Inhaber 21.12.2026). Leer: die Zahlungsdatei entsteht wie bisher allein.
* ``wage_slips.money_event_id`` – das Geldereignis «Lohnlauf», mit dem die Abrechnung freigegeben wurde (gesetzt
  beim Anlegen, die Tabelle ist append-only); Index ``ix_wage_slips_money_event``. Die Beträge stehen nur in der
  Abrechnung (geheim im Log), nie in ``money_lines``.
* Checks: eine Zahlungsdatei und Spesen tragen ihr Dokument (``ck_money_events_pay_document``), die drei Arten
  des Lohns stehen an keinem Beleg (``ck_money_events_pay_voucher``).
* Keine Datenänderung: es gibt noch kein Geldereignis dieser Arten; ältere Abrechnungen bleiben ohne.

Revision ID: 232
Revises: 231
"""

from alembic import op

revision = "232"
down_revision = "231"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE company_settings ADD COLUMN IF NOT EXISTS pay_checker_object_id bigint;
ALTER TABLE wage_slips
  ADD COLUMN IF NOT EXISTS money_event_id bigint REFERENCES money_events (id) ON DELETE RESTRICT;
CREATE INDEX IF NOT EXISTS ix_wage_slips_money_event ON wage_slips (money_event_id);
ALTER TABLE money_events DROP CONSTRAINT IF EXISTS ck_money_events_pay_document;
ALTER TABLE money_events ADD CONSTRAINT ck_money_events_pay_document
  CHECK (kind NOT IN ('payment_file', 'expenses') OR document_id IS NOT NULL);
ALTER TABLE money_events DROP CONSTRAINT IF EXISTS ck_money_events_pay_voucher;
ALTER TABLE money_events ADD CONSTRAINT ck_money_events_pay_voucher
  CHECK (kind NOT IN ('payroll', 'payment_file', 'expenses') OR voucher_id IS NULL);
""")


def downgrade() -> None:
    raise RuntimeError("232 wird nicht zurückgenommen – eine neue Migration korrigiert.")
