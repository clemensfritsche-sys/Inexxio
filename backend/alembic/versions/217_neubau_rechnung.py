"""Neubau E2 «Rechnung stellen» (Bauplan §4 E2, Zielbild Fassung 9 Teil 3 und 6): **die ersten neuen Tabellen.**

* ``templates`` – die Vorlage (eigene Objektnummer): Name, Sparte.
* ``versions`` – die Fassung «<Nummer>-<n>» einer Vorlage (später auch eines Artikels): eingefrorener
  Inhalt (Start · Schritte · Schluss), Grund, wer, wann. ``n`` lückenlos je Ding (R3, Vergabe unter
  Sperre, eindeutig); **append-only** – eine freigegebene Fassung ändert sich nie (R19).
* ``orders`` – der Auftrag (eigene Objektnummer) nach einer Vorlage-Fassung (R24: die Fassung ändert sich
  nie, Trigger), Partei, Gesellschaft, Termin «nicht vor» · «fertig bis», «gehört zu», Sparte.
* ``vouchers`` · ``voucher_lines`` – der Beleg (keine eigene Nummer, Abschnitt «Geld»): an **genau einem
  Ort** – einem Auftrag oder einer eigenen Gesellschaft mit Kostenart (R58, Check); Positionen mit
  Steuercode und Grund bei Preis 0 (R68).
* ``money_events`` · ``money_lines`` – das Geldereignis in seiner festen Form (L7, R64): Journalnummer
  je Gesellschaft (eindeutig, unter Sperre vergeben – keine Sequenz, R5), Papier eindeutig (1:1, R5),
  Beträge je Steuercode; **append-only**.
* ``periods`` – «abgeschlossen bis» je Gesellschaft (R66, T13); **append-only**.

Die append-only-Trigger und die Log-Trigger schreibt der Start (``domain/log``).

Revision ID: 217
Revises: 216
"""

from alembic import op

revision = "217"
down_revision = "216"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE TABLE IF NOT EXISTS templates (
  id bigserial PRIMARY KEY,
  object_id bigint NOT NULL UNIQUE,
  name varchar(200) NOT NULL,
  branch varchar(80),
  created_by bigint,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS versions (
  id bigserial PRIMARY KEY,
  thing_object_id bigint NOT NULL,
  n integer NOT NULL CHECK (n >= 1),
  content jsonb NOT NULL,
  reason text NOT NULL CHECK (length(btrim(reason)) > 0),
  released_by bigint NOT NULL,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL,
  CONSTRAINT uq_versions_thing_n UNIQUE (thing_object_id, n)
);

CREATE TABLE IF NOT EXISTS orders (
  id bigserial PRIMARY KEY,
  object_id bigint NOT NULL UNIQUE,
  version_id bigint NOT NULL REFERENCES versions (id) ON DELETE RESTRICT,
  party_object_id bigint NOT NULL,
  company_object_id bigint NOT NULL,
  title varchar(200),
  branch varchar(80),
  not_before date,
  due date,
  belongs_to bigint CHECK (belongs_to IS NULL OR belongs_to <> object_id),
  created_by bigint,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_orders_party ON orders (party_object_id);
CREATE INDEX IF NOT EXISTS ix_orders_belongs_to ON orders (belongs_to);

CREATE OR REPLACE FUNCTION orders_version_fixed() RETURNS trigger AS $fn$
BEGIN
  IF NEW.version_id <> OLD.version_id THEN
    RAISE EXCEPTION 'Ein Auftrag läuft nach der Fassung, die beim Anlegen galt (R24).'
      USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END; $fn$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_orders_version_fixed ON orders;
CREATE TRIGGER trg_orders_version_fixed BEFORE UPDATE ON orders
  FOR EACH ROW EXECUTE FUNCTION orders_version_fixed();

CREATE TABLE IF NOT EXISTS vouchers (
  id bigserial PRIMARY KEY,
  order_id bigint REFERENCES orders (id) ON DELETE RESTRICT,
  company_object_id bigint NOT NULL,
  cost_kind varchar(60),
  party_object_id bigint NOT NULL,
  direction varchar(10) NOT NULL CHECK (direction IN ('in', 'out')),
  currency varchar(3) NOT NULL,
  due_days integer NOT NULL CHECK (due_days >= 0),
  created_by bigint,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL,
  CONSTRAINT ck_vouchers_one_place CHECK ((order_id IS NULL) <> (cost_kind IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_vouchers_order_party
  ON vouchers (order_id, party_object_id, direction) WHERE order_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS voucher_lines (
  id bigserial PRIMARY KEY,
  voucher_id bigint NOT NULL REFERENCES vouchers (id) ON DELETE RESTRICT,
  pos integer NOT NULL,
  kind varchar(10) NOT NULL CHECK (kind IN ('service', 'goods')),
  text varchar(500) NOT NULL,
  quantity numeric(14, 3) NOT NULL,
  unit varchar(20),
  price numeric(14, 2) NOT NULL,
  tax_code varchar(20) NOT NULL,
  zero_reason varchar(20) CHECK (zero_reason IN ('garantie', 'kulanz', 'muster', 'geschenk')),
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_voucher_lines_voucher ON voucher_lines (voucher_id);

CREATE TABLE IF NOT EXISTS money_events (
  id bigserial PRIMARY KEY,
  journal_no integer NOT NULL CHECK (journal_no >= 1),
  company_object_id bigint NOT NULL,
  kind varchar(24) NOT NULL CHECK (kind IN ('invoice', 'deposit', 'partial', 'final', 'credit',
    'payment', 'writeoff', 'overpayment', 'offset', 'supplier_invoice', 'import', 'payroll',
    'payment_file', 'expenses')),
  party_object_id bigint,
  payer_object_id bigint,
  voucher_id bigint REFERENCES vouchers (id) ON DELETE RESTRICT,
  document_id bigint UNIQUE REFERENCES documents (id) ON DELETE RESTRICT,
  doc_date date NOT NULL,
  tax_point date NOT NULL,
  period date NOT NULL CHECK (extract(day FROM period) = 1),
  currency varchar(3) NOT NULL,
  rate numeric(14, 6),
  rate_source varchar(40),
  rate_date date,
  service_from date,
  service_to date,
  supplier_number varchar(60),
  created_by bigint,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL,
  CONSTRAINT uq_money_events_journal UNIQUE (company_object_id, journal_no),
  CONSTRAINT ck_money_events_rate CHECK (currency = 'CHF'
    OR (rate IS NOT NULL AND rate_source IS NOT NULL AND rate_date IS NOT NULL)),
  CONSTRAINT ck_money_events_paper CHECK (
    kind NOT IN ('invoice', 'deposit', 'partial', 'final', 'credit') OR document_id IS NOT NULL),
  CONSTRAINT ck_money_events_service CHECK (
    service_from IS NULL OR service_to IS NULL OR service_from <= service_to)
);
CREATE INDEX IF NOT EXISTS ix_money_events_voucher ON money_events (voucher_id);

CREATE TABLE IF NOT EXISTS money_lines (
  id bigserial PRIMARY KEY,
  money_event_id bigint NOT NULL REFERENCES money_events (id) ON DELETE RESTRICT,
  tax_code varchar(20) NOT NULL,
  rate numeric(5, 2) NOT NULL,
  net numeric(14, 2) NOT NULL,
  tax numeric(14, 2) NOT NULL,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL,
  CONSTRAINT uq_money_lines_code UNIQUE (money_event_id, tax_code)
);

CREATE TABLE IF NOT EXISTS periods (
  id bigserial PRIMARY KEY,
  company_object_id bigint NOT NULL,
  closed_until date NOT NULL,
  created_by bigint,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_periods_company ON periods (company_object_id, closed_until);
""")


def downgrade() -> None:
    raise RuntimeError("217 lässt sich nicht zurückdrehen – Geldereignisse sind Buchungsbelege (R71).")
