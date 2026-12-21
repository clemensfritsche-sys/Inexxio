"""E5b-2 «Zoll, Proforma, Ausfuhrnachweis» (Bau-Soll ``docs/konzept/neubau/e5b-e6-ausland-ausgaben.md`` §3).

* ``voucher_lines.hs_code`` (Zolltarifnummer in der einen Form «8431.10», ``domain/hs``), ``origin`` (das
  Ursprungsland, ISO-2) und ``customs_value`` (der Zollwert je Einheit – Pflicht erst bei Preis 0) – Angaben nur
  einer Ware (``ck_voucher_lines_customs_goods``); Pflicht werden sie erst beim Papier und nur mit Ausfuhr
  (``domain/money.customs_problem``).
* ``money_events.rate_source`` dazu «Kasse» (Befund der Prüfung von E5b-1: eine Barzahlung in Fremdwährung mit
  Franken-Betrag kommt nicht von der Bank).
* Keine Datenänderung: jede bestehende Zeile erfüllt die neuen Prüfungen (die Spalten sind leer).

Revision ID: 228
Revises: 227
"""

from alembic import op

revision = "228"
down_revision = "227"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE voucher_lines ADD COLUMN IF NOT EXISTS hs_code varchar(10);
ALTER TABLE voucher_lines ADD COLUMN IF NOT EXISTS origin varchar(2);
ALTER TABLE voucher_lines ADD COLUMN IF NOT EXISTS customs_value numeric(14, 2);
ALTER TABLE voucher_lines DROP CONSTRAINT IF EXISTS ck_voucher_lines_origin;
ALTER TABLE voucher_lines ADD CONSTRAINT ck_voucher_lines_origin CHECK (origin ~ '^[A-Z]{2}$');
ALTER TABLE voucher_lines DROP CONSTRAINT IF EXISTS ck_voucher_lines_customs_value;
ALTER TABLE voucher_lines ADD CONSTRAINT ck_voucher_lines_customs_value CHECK (customs_value >= 0);
ALTER TABLE voucher_lines DROP CONSTRAINT IF EXISTS ck_voucher_lines_customs_goods;
ALTER TABLE voucher_lines ADD CONSTRAINT ck_voucher_lines_customs_goods
  CHECK (kind = 'goods' OR (hs_code IS NULL AND origin IS NULL AND customs_value IS NULL));

ALTER TABLE money_events DROP CONSTRAINT IF EXISTS ck_money_events_rate_source;
ALTER TABLE money_events ADD CONSTRAINT ck_money_events_rate_source
  CHECK (rate_source IS NULL OR rate_source IN ('ESTV-Monatsmittel', 'Bank', 'Karte', 'Kasse'));
""")


def downgrade() -> None:
    raise RuntimeError("228 wird nicht zurückgenommen – eine neue Migration korrigiert.")
