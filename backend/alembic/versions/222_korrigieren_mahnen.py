"""Neubau E5a «Korrigieren und mahnen» (Soll ``docs/konzept/neubau/e5-korrigieren-mahnen-ausland.md``;
R5, R60, R64, R66, R75 als Hinweis).

* ``money_events.kind`` kennt ``refund`` (Rückzahlung – Geld geht an die Partei zurück) und ``fee``
  (die Rechnung «Stornogebühr»); ``credit`` war schon da.
* ``money_events.credits_id`` – eine Gutschrift zeigt auf **genau eine** Rechnung (Check: genau die
  Gutschrift hat sie); ihr Grund ist Pflicht wie an Ausbuchung und Gegenbuchung; eine Rückzahlung
  trägt ihren Weg.
* ``credit_lines`` – je Position, was eine Gutschrift «je Position» mindert (Menge oder Betrag netto);
  so lässt sich dieselbe Position nie zweimal ganz gutschreiben. **append-only**.
* ``cancellations`` – der Storno eines Belegs: genau einer je Beleg, mit Grund und der Rechnung der
  Stornogebühr, wenn es eine gibt. **append-only** (ein Storno wird nicht zurückgenommen).
* ``reminders`` – die Mahnung: eine Zeile je Rechnung und Stufe (1–3), ihr Papier (eindeutig), der
  offene Betrag und die neue Frist. Kein Geldereignis. **append-only**.

Die append-only- und Log-Trigger schreibt der Start (``domain/log``).

Revision ID: 222
Revises: 221
"""

from alembic import op

revision = "222"
down_revision = "221"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE money_events DROP CONSTRAINT IF EXISTS money_events_kind_check;
ALTER TABLE money_events
  ADD CONSTRAINT money_events_kind_check CHECK (kind IN ('invoice', 'deposit', 'partial', 'final',
    'credit', 'fee', 'payment', 'refund', 'writeoff', 'overpayment', 'offset', 'supplier_invoice',
    'import', 'payroll', 'payment_file', 'expenses'));

ALTER TABLE money_events
  ADD COLUMN IF NOT EXISTS credits_id bigint REFERENCES money_events (id) ON DELETE RESTRICT;
CREATE INDEX IF NOT EXISTS ix_money_events_credits ON money_events (credits_id);

ALTER TABLE money_events DROP CONSTRAINT IF EXISTS ck_money_events_paper;
ALTER TABLE money_events
  ADD CONSTRAINT ck_money_events_paper CHECK (
    kind NOT IN ('invoice', 'deposit', 'partial', 'final', 'credit', 'fee') OR document_id IS NOT NULL),
  ADD CONSTRAINT ck_money_events_credit CHECK ((kind = 'credit') = (credits_id IS NOT NULL)),
  ADD CONSTRAINT ck_money_events_refund_method CHECK (kind <> 'refund' OR method IS NOT NULL);

ALTER TABLE money_events DROP CONSTRAINT IF EXISTS ck_money_events_reason;
ALTER TABLE money_events
  ADD CONSTRAINT ck_money_events_reason
    CHECK (kind NOT IN ('writeoff', 'offset', 'credit') OR length(btrim(coalesce(reason, ''))) > 0);

CREATE TABLE IF NOT EXISTS credit_lines (
  id bigserial PRIMARY KEY,
  money_event_id bigint NOT NULL REFERENCES money_events (id) ON DELETE RESTRICT,
  voucher_line_id bigint NOT NULL REFERENCES voucher_lines (id) ON DELETE RESTRICT,
  quantity numeric(14, 3) CHECK (quantity IS NULL OR quantity > 0),
  net numeric(14, 2) NOT NULL CHECK (net > 0),
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_credit_lines_event ON credit_lines (money_event_id);
CREATE INDEX IF NOT EXISTS ix_credit_lines_line ON credit_lines (voucher_line_id);

CREATE TABLE IF NOT EXISTS cancellations (
  id bigserial PRIMARY KEY,
  voucher_id bigint NOT NULL UNIQUE REFERENCES vouchers (id) ON DELETE RESTRICT,
  reason varchar(200) NOT NULL CHECK (length(btrim(reason)) > 0),
  fee_event_id bigint UNIQUE REFERENCES money_events (id) ON DELETE RESTRICT,
  created_by bigint,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS reminders (
  id bigserial PRIMARY KEY,
  money_event_id bigint NOT NULL REFERENCES money_events (id) ON DELETE RESTRICT,
  level integer NOT NULL CHECK (level BETWEEN 1 AND 3),
  document_id bigint NOT NULL UNIQUE REFERENCES documents (id) ON DELETE RESTRICT,
  open_amount numeric(14, 2) NOT NULL,
  currency varchar(3) NOT NULL,
  pay_until date NOT NULL,
  created_by bigint,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL,
  CONSTRAINT uq_reminders_level UNIQUE (money_event_id, level)
);
""")


def downgrade() -> None:
    raise RuntimeError("222 lässt sich nicht zurückdrehen – Gutschrift, Storno und Mahnung sind Belege (R71).")
