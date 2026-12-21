"""Neubau E4 «Offerte, Zusage, Anzahlung, Schlussrechnung» (Soll ``docs/konzept/neubau/e4-offerte-schluss.md``;
R15, R45, R61, Tor T2).

* ``vouchers.ownership`` – die Eigentumswahl am Beleg (R15): ``party`` (geht an die Partei) · ``us``
  (bleibt bei uns); leer, solange niemand gewählt hat (Pflicht erst bei Ware – das prüft der Dienst).
* ``offers`` – die Offerte eines Belegs: ihr Papier (Dokument, eindeutig: Offertnummer = Objektnummer),
  der Fingerabdruck der Positionen und der Eigentumswahl, «gültig bis», das Total brutto. Eine neue
  Offerte löst die alte ab (die jüngste gilt); **append-only**.
* ``acceptances`` – die Zusage: **genau eine je Beleg und je Offerte** (eindeutig), wer (Name, Person),
  wie (``link`` · ``mail`` · ``phone`` · ``letter`` · ``site``), optional ein Dokument (die
  unterschriebene Bestellung), wann; **append-only** – zurückgenommen wird in E4 nichts (Storno E5).
* ``money_events.kind`` kennt ``deposit`` und ``partial`` schon seit 217 (Check unverändert).

Die append-only- und Log-Trigger schreibt der Start (``domain/log``).

Revision ID: 219
Revises: 218
"""

from alembic import op

revision = "219"
down_revision = "218"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE vouchers
  ADD COLUMN IF NOT EXISTS ownership varchar(10);
ALTER TABLE vouchers
  ADD CONSTRAINT vouchers_ownership_check CHECK (ownership IN ('party', 'us'));

CREATE TABLE IF NOT EXISTS offers (
  id bigserial PRIMARY KEY,
  voucher_id bigint NOT NULL REFERENCES vouchers (id) ON DELETE RESTRICT,
  document_id bigint NOT NULL UNIQUE REFERENCES documents (id) ON DELETE RESTRICT,
  fingerprint varchar(64) NOT NULL,
  valid_until date NOT NULL,
  gross numeric(14, 2) NOT NULL,
  created_by bigint,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_offers_voucher ON offers (voucher_id);

CREATE TABLE IF NOT EXISTS acceptances (
  id bigserial PRIMARY KEY,
  voucher_id bigint NOT NULL UNIQUE REFERENCES vouchers (id) ON DELETE RESTRICT,
  offer_id bigint NOT NULL UNIQUE REFERENCES offers (id) ON DELETE RESTRICT,
  name varchar(200) NOT NULL CHECK (length(btrim(name)) > 0),
  person_object_id bigint,
  via varchar(10) NOT NULL CHECK (via IN ('link', 'mail', 'phone', 'letter', 'site')),
  document_id bigint REFERENCES documents (id) ON DELETE RESTRICT,
  at timestamptz NOT NULL,
  created_by bigint,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL
);
""")


def downgrade() -> None:
    raise RuntimeError("219 lässt sich nicht zurückdrehen – Offerte und Zusage sind Belege (R71).")
