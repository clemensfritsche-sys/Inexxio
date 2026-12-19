"""Neubau E3 «Geld kommt herein» (Soll ``docs/konzept/neubau/e3-geld-herein.md``; R65, R67).

Vier Spalten an ``money_events`` – Zahlung, Ausbuchung, Überzahlung und Gegenbuchung sind Geldereignisse
wie die Rechnung (E2), sie brauchen nur noch:

* ``method`` – der Weg einer Zahlung: ``bank`` · ``cash`` · ``card`` · ``online`` (Pflicht an einer
  Zahlung; ``online`` bucht nur der Zahlungsdienst – das prüft der Dienst, nicht die Datenbank).
* ``reference`` – die Referenz der Bank bzw. die Kennung des Zahlungsdienstes (≤ 80); **eindeutig je
  Gesellschaft**, wo gesetzt: dieselbe Gutschrift zweimal eingelesen bucht nichts doppelt.
* ``reverses_id`` – die Gegenbuchung zeigt auf ihr Original; **eindeutig**: je Original genau eine.
* ``reason`` – der Grund (≤ 200): Pflicht an Ausbuchung und Gegenbuchung.

Revision ID: 218
Revises: 217
"""

from alembic import op

revision = "218"
down_revision = "217"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE money_events
  ADD COLUMN IF NOT EXISTS method varchar(10),
  ADD COLUMN IF NOT EXISTS reference varchar(80),
  ADD COLUMN IF NOT EXISTS reverses_id bigint UNIQUE REFERENCES money_events (id) ON DELETE RESTRICT,
  ADD COLUMN IF NOT EXISTS reason varchar(200);

ALTER TABLE money_events
  ADD CONSTRAINT money_events_method_check
    CHECK (method IN ('bank', 'cash', 'card', 'online')),
  ADD CONSTRAINT ck_money_events_payment_method
    CHECK (kind <> 'payment' OR method IS NOT NULL),
  ADD CONSTRAINT ck_money_events_offset
    CHECK ((kind = 'offset') = (reverses_id IS NOT NULL)),
  ADD CONSTRAINT ck_money_events_reason
    CHECK (kind NOT IN ('writeoff', 'offset') OR length(btrim(coalesce(reason, ''))) > 0);

CREATE UNIQUE INDEX IF NOT EXISTS uq_money_events_reference
  ON money_events (company_object_id, reference) WHERE reference IS NOT NULL;
""")


def downgrade() -> None:
    raise RuntimeError("218 lässt sich nicht zurückdrehen – Geldereignisse sind Buchungsbelege (R71).")
