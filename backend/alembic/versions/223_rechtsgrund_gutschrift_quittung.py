"""E5 Runde 2 – Rechtsgrund der Stornogebühr und Gutschrift zur Quittung (Entscheide
``docs/konzept/neubau/e5-runde2-entscheide.md`` A1, A2).

* ``cancellations.fee_kind`` – der Rechtsgrund der Stornogebühr: ``remuneration`` (Entgelt – Entschädigung
  für erbrachte Arbeit oder einvernehmliche Auflösung, mit Steuercode) · ``damages`` (Schadenersatz –
  Annullierungsentschädigung nach AGB oder Reugeld, nicht der MWST unterliegend, MWSTG Art. 18 Abs. 2
  Bst. i). Genau dann gesetzt, wenn es eine Gebühr gibt; die Gebühren vor dieser Migration waren alle mit
  Steuercode gestellt, also Entgelt.
* ``money_events.credits_id`` darf auch an einer **Rückzahlung** stehen: sie zeigt dann auf die Zahlung,
  deren Quittung sie korrigiert – und genau dann trägt sie ihr Papier «Gutschrift zur Quittung». Eine
  Gutschrift zeigt weiter immer auf ihre Rechnung.

Revision ID: 223
Revises: 222
"""

from alembic import op

revision = "223"
down_revision = "222"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE cancellations ADD COLUMN IF NOT EXISTS fee_kind varchar(20);
UPDATE cancellations SET fee_kind = 'remuneration' WHERE fee_event_id IS NOT NULL AND fee_kind IS NULL;
ALTER TABLE cancellations
  ADD CONSTRAINT cancellations_fee_kind_check CHECK (fee_kind IN ('remuneration', 'damages')),
  ADD CONSTRAINT ck_cancellations_fee_kind CHECK ((fee_event_id IS NULL) = (fee_kind IS NULL));

ALTER TABLE money_events DROP CONSTRAINT IF EXISTS ck_money_events_credit;
ALTER TABLE money_events
  ADD CONSTRAINT ck_money_events_credit CHECK (kind <> 'credit' OR credits_id IS NOT NULL),
  ADD CONSTRAINT ck_money_events_credits_kind CHECK (credits_id IS NULL OR kind IN ('credit', 'refund')),
  ADD CONSTRAINT ck_money_events_refund_paper
    CHECK (kind <> 'refund' OR (credits_id IS NULL) = (document_id IS NULL));
""")


def downgrade() -> None:
    raise RuntimeError("223 wird nicht zurückgenommen – eine neue Migration korrigiert.")
