"""Buchhaltung 3a und 3b: Kontenplan, Umbuchung, Festschreiben (22.12.2026).

``ledger_moves`` – eine Umbuchung zwischen zwei Konten, mit Grund · ``ledger_closings`` – ein festgeschriebener Monat mit der Prüfsumme
seines Kontenplans und seiner Buchungen, verkettet · ``ledger_posts`` – jede festgeschriebene Buchung. Alle append-only.
Neue Geldereignisse «vat» (MWST freigegeben) und «rebook» (Umbuchung). Ein Eintrag von Hand in der MWST sagt, wofür er ist
(``vat_entries.cost_kind``). Eine zurückgenommene Spesenzeile bekommt ihre Gegenbuchung im Journal (bisher fehlte sie).

Revision ID: 254
Revises: 253
"""

from alembic import op

revision = "254"
down_revision = "253"
branch_labels = None
depends_on = None

KINDS = ("'invoice', 'deposit', 'partial', 'final', 'credit', 'fee', 'payment', 'refund', 'writeoff', 'overpayment', 'offset', "
         "'supplier_invoice', 'import', 'payroll', 'payment_file', 'expenses', 'depreciation', 'bank', 'takeover'")


def _kinds(kinds: str) -> str:
    return f"""
ALTER TABLE money_events DROP CONSTRAINT IF EXISTS money_events_kind_check;
ALTER TABLE money_events ADD CONSTRAINT money_events_kind_check CHECK (kind IN ({kinds}));
"""


def upgrade() -> None:
    op.execute(_kinds(KINDS + ", 'vat', 'rebook'"))
    op.execute("""
ALTER TABLE vat_releases ADD COLUMN IF NOT EXISTS money_event_id bigint REFERENCES money_events (id) ON DELETE RESTRICT;
CREATE UNIQUE INDEX IF NOT EXISTS uq_vat_releases_event ON vat_releases (money_event_id);
ALTER TABLE vat_entries ADD COLUMN IF NOT EXISTS cost_kind varchar(20);

CREATE TABLE IF NOT EXISTS ledger_moves (
  id bigserial PRIMARY KEY,
  company_object_id bigint NOT NULL,
  money_event_id bigint NOT NULL REFERENCES money_events (id) ON DELETE RESTRICT,
  debit smallint NOT NULL,
  credit smallint NOT NULL,
  amount numeric(14, 2) NOT NULL,
  reason varchar(200) NOT NULL,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_ledger_moves_amount CHECK (amount > 0),
  CONSTRAINT ck_ledger_moves_two CHECK (debit <> credit),
  CONSTRAINT ck_ledger_moves_reason CHECK (length(btrim(reason)) > 0),
  CONSTRAINT uq_ledger_moves_event UNIQUE (money_event_id)
);
CREATE INDEX IF NOT EXISTS ix_ledger_moves_company ON ledger_moves (company_object_id);

CREATE TABLE IF NOT EXISTS ledger_closings (
  id bigserial PRIMARY KEY,
  company_object_id bigint NOT NULL,
  month date NOT NULL,
  plan varchar(64) NOT NULL,
  document_id bigint NOT NULL REFERENCES documents (id) ON DELETE RESTRICT,
  posts integer NOT NULL,
  sha256 varchar(64) NOT NULL,
  previous varchar(64),
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_ledger_closings_month CHECK (extract(day FROM month) = 1),
  CONSTRAINT uq_ledger_closings_month UNIQUE (company_object_id, month)
);
CREATE INDEX IF NOT EXISTS ix_ledger_closings_document ON ledger_closings (document_id);

CREATE TABLE IF NOT EXISTS ledger_posts (
  id bigserial PRIMARY KEY,
  closing_id bigint NOT NULL REFERENCES ledger_closings (id) ON DELETE RESTRICT,
  source varchar(40) NOT NULL,
  account smallint NOT NULL,
  chf numeric(14, 2) NOT NULL,
  day date NOT NULL,
  journal_no integer,
  text varchar(200) NOT NULL,
  object_id bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_ledger_posts_chf CHECK (chf <> 0),
  CONSTRAINT uq_ledger_posts_source UNIQUE (source, account)
);
CREATE INDEX IF NOT EXISTS ix_ledger_posts_closing ON ledger_posts (closing_id);
""")
    # Die Gegenbuchung zu jeder schon zurückgenommenen Spesenzeile – im Monat der Rücknahme, sonst im nächsten offenen.
    op.execute("""
INSERT INTO money_events (journal_no, company_object_id, kind, doc_date, tax_point, period, currency, reverses_id, reason, booking_no)
SELECT (SELECT coalesce(max(j.journal_no), 0) FROM money_events j WHERE j.company_object_id = e.company_object_id)
         + row_number() OVER (PARTITION BY e.company_object_id ORDER BY g.id),
       e.company_object_id, 'offset', (g.created_at AT TIME ZONE 'Europe/Zurich')::date, (g.created_at AT TIME ZONE 'Europe/Zurich')::date,
       greatest(e.period, date_trunc('month', g.created_at AT TIME ZONE 'Europe/Zurich')::date,
                coalesce((SELECT max(p.closed_until) + 1 FROM periods p WHERE p.company_object_id = e.company_object_id), e.period)),
       'CHF', e.id, 'Spesenzeile zurückgenommen', 1
  FROM pay_lines l JOIN pay_lines g ON g.voids_id = l.id JOIN money_events e ON e.document_id = l.document_id AND e.kind = 'expenses'
 WHERE l.art = 'expenses' AND NOT EXISTS (SELECT 1 FROM money_events o WHERE o.reverses_id = e.id);
""")


def downgrade() -> None:
    op.execute("""
DROP TABLE IF EXISTS ledger_posts; DROP TABLE IF EXISTS ledger_closings; DROP TABLE IF EXISTS ledger_moves;
ALTER TABLE vat_entries DROP COLUMN IF EXISTS cost_kind;
DROP INDEX IF EXISTS uq_vat_releases_event;
ALTER TABLE vat_releases DROP COLUMN IF EXISTS money_event_id;
""")
    op.execute(_kinds(KINDS))
