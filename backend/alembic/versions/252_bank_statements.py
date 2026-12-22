"""Der Kontoauszug vollständig (Buchhaltung 2a, 22.12.2026).

``bank_accounts`` – die Bankkonten einer eigenen Gesellschaft (IBAN, Währung) · ``bank_statements`` – je gelesenem Auszug bzw.
Seite Zeitraum, Anfangs- und Schlussstand der Bank · ``bank_lines`` – jede gebuchte Zeile, je Konto genau einmal. Auszug und
Zeile sind append-only; der Kontostand ist abgeleitet.

Revision ID: 252
Revises: 251
"""

from alembic import op

revision = "252"
down_revision = "251"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE TABLE IF NOT EXISTS bank_accounts (
  id bigserial PRIMARY KEY,
  company_object_id bigint NOT NULL,
  iban varchar(34) NOT NULL,
  currency varchar(3) NOT NULL,
  created_by bigint,
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_bank_accounts_currency CHECK (currency IN ('CHF', 'EUR'))
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_bank_accounts_iban ON bank_accounts (iban) WHERE is_active;
CREATE INDEX IF NOT EXISTS ix_bank_accounts_company ON bank_accounts (company_object_id);

CREATE TABLE IF NOT EXISTS bank_statements (
  id bigserial PRIMARY KEY,
  account_id bigint NOT NULL REFERENCES bank_accounts (id) ON DELETE RESTRICT,
  mark text NOT NULL,
  number text,
  page integer NOT NULL,
  last_page boolean NOT NULL,
  start_on date NOT NULL,
  end_on date NOT NULL,
  opening numeric(14, 2) NOT NULL,
  closing numeric(14, 2) NOT NULL,
  document_id bigint NOT NULL REFERENCES documents (id) ON DELETE RESTRICT,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_bank_statements_span CHECK (start_on <= end_on),
  CONSTRAINT uq_bank_statements_mark UNIQUE (account_id, mark)
);
CREATE INDEX IF NOT EXISTS ix_bank_statements_document ON bank_statements (document_id);

CREATE TABLE IF NOT EXISTS bank_lines (
  id bigserial PRIMARY KEY,
  account_id bigint NOT NULL REFERENCES bank_accounts (id) ON DELETE RESTRICT,
  statement_id bigint NOT NULL REFERENCES bank_statements (id) ON DELETE RESTRICT,
  entry text NOT NULL,
  position integer NOT NULL,
  key text NOT NULL,
  booked_on date NOT NULL,
  value_on date NOT NULL,
  amount numeric(14, 2) NOT NULL,
  reference text,
  party text,
  text text,
  reversal boolean NOT NULL,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_bank_lines_amount CHECK (amount <> 0),
  CONSTRAINT uq_bank_lines_entry UNIQUE (account_id, entry, position)
);
CREATE INDEX IF NOT EXISTS ix_bank_lines_account_day ON bank_lines (account_id, booked_on);
CREATE INDEX IF NOT EXISTS ix_bank_lines_statement ON bank_lines (statement_id);
""")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS bank_lines; DROP TABLE IF EXISTS bank_statements; DROP TABLE IF EXISTS bank_accounts;")
