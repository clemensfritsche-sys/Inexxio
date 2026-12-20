"""E5b-1 «Währung und Kurs» (Bau-Soll ``docs/konzept/neubau/e5b-e6-ausland-ausgaben.md`` §2).

* ``fx_rates`` – der Kurs je Währung und Monat (ESTV-Monatsmittel), append-only: eine Korrektur ist eine
  neue Zeile, die jüngste je Währung und Monat gilt (``services/fx.rate_of``).
* ``money_lines.net_chf`` · ``tax_chf`` – der Betrag je Steuercode in Franken, eingefroren mit dem Kurs des
  Ereignisses (W5). Bestehende Zeilen sind Franken (bis E5b ging keine Fremdwährung, ``money.currency_problem``):
  sie bekommen ``net``/``tax``. Gäbe es schon ein Ereignis in Fremdwährung, bricht die Migration ab – es hätte
  nie entstehen dürfen, und eine Umrechnung im Nachhinein wäre eine erfundene Zahl.
* ``money_events.rate_source`` nur noch «ESTV-Monatsmittel» · «Bank» · «Karte».

Revision ID: 227
Revises: 226
"""

from alembic import op

revision = "227"
down_revision = "226"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE TABLE IF NOT EXISTS fx_rates (
  id bigserial PRIMARY KEY,
  currency varchar(3) NOT NULL,
  month date NOT NULL,
  rate numeric(14, 6) NOT NULL,
  source varchar(40) NOT NULL DEFAULT 'ESTV-Monatsmittel',
  created_by bigint,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL,
  CONSTRAINT ck_fx_rates_currency CHECK (currency <> 'CHF'),
  CONSTRAINT ck_fx_rates_month CHECK (extract(day FROM month) = 1),
  CONSTRAINT ck_fx_rates_rate CHECK (rate > 0)
);
CREATE INDEX IF NOT EXISTS ix_fx_rates_currency_month ON fx_rates (currency, month, id);

DO $m$ BEGIN
  IF EXISTS (SELECT 1 FROM money_events WHERE currency <> 'CHF') THEN
    RAISE EXCEPTION '227: ein Geldereignis in Fremdwährung ohne Franken-Betrag – von Hand klären';
  END IF;
END $m$;

ALTER TABLE money_lines ADD COLUMN IF NOT EXISTS net_chf numeric(14, 2);
ALTER TABLE money_lines ADD COLUMN IF NOT EXISTS tax_chf numeric(14, 2);
DO $m$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'trg_money_lines_append_only') THEN
    ALTER TABLE money_lines DISABLE TRIGGER trg_money_lines_append_only;
  END IF;
  UPDATE money_lines SET net_chf = net, tax_chf = tax WHERE net_chf IS NULL OR tax_chf IS NULL;
  IF EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'trg_money_lines_append_only') THEN
    ALTER TABLE money_lines ENABLE TRIGGER trg_money_lines_append_only;
  END IF;
END $m$;
ALTER TABLE money_lines ALTER COLUMN net_chf SET NOT NULL;
ALTER TABLE money_lines ALTER COLUMN tax_chf SET NOT NULL;

ALTER TABLE money_events DROP CONSTRAINT IF EXISTS ck_money_events_rate_source;
ALTER TABLE money_events ADD CONSTRAINT ck_money_events_rate_source
  CHECK (rate_source IS NULL OR rate_source IN ('ESTV-Monatsmittel', 'Bank', 'Karte'));
""")


def downgrade() -> None:
    raise RuntimeError("227 wird nicht zurückgenommen – Kurse und Franken-Beträge sind append-only.")
