"""Jede Bankzeile erklärt (Buchhaltung 2b, 22.12.2026).

``bank_explanations`` – was eine Bankzeile ist: ein Wort, die Zeilen, die Zahlungen dahinter, das Geldereignis, das dabei entstand;
zurückgenommen wird mit einer eigenen Zeile und Grund · ``takeovers`` – der Kauf des Betriebs mit seiner Aufteilung. Beide
append-only. Neue Geldereignisse «bank» und «takeover»; eine Lieferantenrechnung kann privat bezahlt sein (``private``).

Revision ID: 253
Revises: 252
"""

from alembic import op

revision = "253"
down_revision = "252"
branch_labels = None
depends_on = None

KINDS = ("'invoice', 'deposit', 'partial', 'final', 'credit', 'fee', 'payment', 'refund', 'writeoff', 'overpayment', 'offset', "
         "'supplier_invoice', 'import', 'payroll', 'payment_file', 'expenses', 'depreciation'")


def _checks(kinds: str, methods: str, again: str) -> str:
    return f"""
ALTER TABLE money_events DROP CONSTRAINT IF EXISTS money_events_kind_check;
ALTER TABLE money_events ADD CONSTRAINT money_events_kind_check CHECK (kind IN ({kinds}));
ALTER TABLE money_events DROP CONSTRAINT IF EXISTS money_events_method_check;
ALTER TABLE money_events ADD CONSTRAINT money_events_method_check CHECK (method IN ({methods}));
ALTER TABLE money_events DROP CONSTRAINT IF EXISTS ck_money_events_booking_no;
ALTER TABLE money_events ADD CONSTRAINT ck_money_events_booking_no CHECK (booking_no = 1 OR (booking_no > 1 AND kind IN ({again})));
"""


def upgrade() -> None:
    op.execute(_checks(KINDS + ", 'bank', 'takeover'", "'bank', 'cash', 'card', 'online', 'private'", "'import', 'takeover'"))
    op.execute("""
CREATE TABLE IF NOT EXISTS bank_explanations (
  id bigserial PRIMARY KEY,
  company_object_id bigint NOT NULL,
  word varchar(20) NOT NULL,
  line_ids bigint[] NOT NULL,
  event_ids bigint[] NOT NULL,
  money_event_id bigint REFERENCES money_events (id) ON DELETE RESTRICT,
  document_id bigint REFERENCES documents (id) ON DELETE RESTRICT,
  note varchar(200),
  undoes_id bigint REFERENCES bank_explanations (id) ON DELETE RESTRICT,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_bank_explanations_lines CHECK (cardinality(line_ids) > 0),
  CONSTRAINT ck_bank_explanations_undo CHECK (undoes_id IS NULL OR length(btrim(coalesce(note, ''))) > 0)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_bank_explanations_undoes ON bank_explanations (undoes_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_bank_explanations_event ON bank_explanations (money_event_id);
CREATE INDEX IF NOT EXISTS ix_bank_explanations_company ON bank_explanations (company_object_id);
CREATE INDEX IF NOT EXISTS ix_bank_explanations_lines ON bank_explanations USING gin (line_ids);
CREATE INDEX IF NOT EXISTS ix_bank_explanations_document ON bank_explanations (document_id);

CREATE TABLE IF NOT EXISTS takeovers (
  id bigserial PRIMARY KEY,
  company_object_id bigint NOT NULL,
  money_event_id bigint NOT NULL REFERENCES money_events (id) ON DELETE RESTRICT,
  seller varchar(200) NOT NULL,
  price numeric(14, 2) NOT NULL,
  assets numeric(14, 2) NOT NULL,
  goods numeric(14, 2) NOT NULL,
  claims numeric(14, 2) NOT NULL,
  goodwill numeric(14, 2) NOT NULL,
  debts numeric(14, 2) NOT NULL,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_takeovers_sum CHECK (price = assets + goods + claims + goodwill - debts AND price > 0),
  CONSTRAINT uq_takeovers_event UNIQUE (money_event_id)
);
CREATE INDEX IF NOT EXISTS ix_takeovers_company ON takeovers (company_object_id);
""")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS takeovers; DROP TABLE IF EXISTS bank_explanations;")
    op.execute(_checks(KINDS, "'bank', 'cash', 'card', 'online'", "'import'"))
