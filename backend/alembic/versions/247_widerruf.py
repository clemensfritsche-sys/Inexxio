"""Der Widerruf eines online geschlossenen Vertrags (Richtlinie 2011/83/EU Art. 11a; Inhaber 22.12.2026).

``withdrawals`` – **genau einer je Zusage** (eindeutig): wer (Name, Person), die Erklärung im Wortlaut und in der
Sprache der Seite, wann. **Append-only**; die Trigger (append-only, Log) schreibt der Start (``domain/log``).

Revision ID: 247
Revises: 246
"""

from alembic import op

revision = "247"
down_revision = "246"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE TABLE IF NOT EXISTS withdrawals (
  id bigserial PRIMARY KEY,
  voucher_id bigint NOT NULL REFERENCES vouchers (id) ON DELETE RESTRICT,
  acceptance_id bigint NOT NULL UNIQUE REFERENCES acceptances (id) ON DELETE RESTRICT,
  name varchar(200) NOT NULL,
  person_object_id bigint,
  statement text NOT NULL,
  lang varchar(2) NOT NULL,
  at timestamptz NOT NULL,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL,
  CONSTRAINT withdrawals_name_check CHECK (length(btrim(name)) > 0),
  CONSTRAINT withdrawals_lang_check CHECK (lang IN ('de', 'fr', 'en', 'it'))
);
CREATE INDEX IF NOT EXISTS ix_withdrawals_voucher ON withdrawals (voucher_id);
""")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS withdrawals")
