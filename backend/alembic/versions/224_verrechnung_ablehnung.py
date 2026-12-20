"""E5 Runde 2 D – Vorlage und Offerte (Entscheide ``docs/konzept/neubau/e5-runde2-entscheide.md`` D1, D4, D5).

* **D1 Verrechnung – eine Frage**: der Inhalt einer Fassung trug zwei Schalter, ``money_before``
  (``nothing`` · ``offer`` · ``deposit``) und ``end.invoice`` (``none`` · ``at_end``). Jetzt EINE Wahl
  ``billing``: ``none`` · ``at_end`` · ``offer`` · ``deposit`` (mit ``deposit_percent`` wie bisher). Jede
  Fassung wird abgebildet: ``deposit`` bzw. ``offer`` bleibt, was es war (auch im widersprüchlichen Paar mit
  «keine Rechnung» – wer Geld vorher verlangt, stellt am Schluss die Rechnung); sonst ``at_end`` bzw.
  ``none``; ohne Wahl am Schluss bleibt ``billing`` leer (eine Lücke, T1). Die beiden alten Teile
  verschwinden aus dem JSON – es gibt keine Spalte zu entfernen. ``versions`` ist append-only: der Trigger
  ruht nur für diese Abbildung (wie in 220).
* **D4 die Anzahlung der Offerte**: ``offers.deposit_percent`` · ``offers.deposit_amount`` (brutto) –
  höchstens eins von beiden; leer bei Offerten ohne Anzahlung und bei allen Offerten vor dieser Migration
  (sie lesen weiter den Anteil ihrer Fassung, ihr Fingerabdruck bleibt gleich).
* **D5 Offerte ablehnen**: ``offer_rejections`` – **genau eine je Offerte** (eindeutig), wer (Name,
  Person), wie (``link`` · ``mail`` · ``phone`` · ``letter`` · ``site``), der freiwillige Grund
  (``price`` · ``date`` · ``competitor`` · ``postponed`` · ``other``) und ein freier Satz, wann;
  **append-only**. Die append-only- und Log-Trigger schreibt der Start (``domain/log``).

Revision ID: 224
Revises: 223
"""

from alembic import op

revision = "224"
down_revision = "223"
branch_labels = None
depends_on = None

_GUARD = ("IF EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'trg_versions_append_only') THEN "
          "ALTER TABLE versions {verb} TRIGGER trg_versions_append_only; END IF;")

_BILLING = """CASE
  WHEN content->>'money_before' = 'deposit' THEN 'deposit'
  WHEN content->>'money_before' = 'offer' THEN 'offer'
  WHEN content->'end'->>'invoice' = 'at_end' THEN 'at_end'
  WHEN content->'end'->>'invoice' = 'none' THEN 'none'
END"""


#: Die Abbildung der Fassungen – eigens, damit der Test sie an alten Inhalten prüft.
VERSIONS_SQL = f"""
DO $m$ BEGIN
{_GUARD.format(verb="DISABLE")}
UPDATE versions
   SET content = (content - 'money_before' - 'end')
                 || jsonb_build_object('billing', {_BILLING})
 WHERE content ? 'money_before' OR content ? 'end' OR NOT content ? 'billing';
UPDATE versions SET content = content - 'deposit_percent'
 WHERE content ? 'deposit_percent' AND content->>'billing' IS DISTINCT FROM 'deposit';
{_GUARD.format(verb="ENABLE")}
END $m$;
"""


def upgrade() -> None:
    op.execute(VERSIONS_SQL)
    op.execute("""

ALTER TABLE offers
  ADD COLUMN IF NOT EXISTS deposit_percent integer,
  ADD COLUMN IF NOT EXISTS deposit_amount numeric(14, 2);
ALTER TABLE offers
  ADD CONSTRAINT offers_deposit_percent_check CHECK (deposit_percent BETWEEN 1 AND 100),
  ADD CONSTRAINT offers_deposit_amount_check CHECK (deposit_amount > 0),
  ADD CONSTRAINT ck_offers_deposit_one CHECK (deposit_percent IS NULL OR deposit_amount IS NULL);

CREATE TABLE IF NOT EXISTS offer_rejections (
  id bigserial PRIMARY KEY,
  voucher_id bigint NOT NULL REFERENCES vouchers (id) ON DELETE RESTRICT,
  offer_id bigint NOT NULL UNIQUE REFERENCES offers (id) ON DELETE RESTRICT,
  name varchar(200) NOT NULL,
  person_object_id bigint,
  via varchar(10) NOT NULL,
  reason varchar(20),
  note text,
  at timestamptz NOT NULL,
  created_by bigint,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL,
  CONSTRAINT offer_rejections_name_check CHECK (length(btrim(name)) > 0),
  CONSTRAINT offer_rejections_via_check CHECK (via IN ('link', 'mail', 'phone', 'letter', 'site')),
  CONSTRAINT offer_rejections_reason_check
    CHECK (reason IN ('price', 'date', 'competitor', 'postponed', 'other')),
  CONSTRAINT offer_rejections_note_check CHECK (length(note) <= 500)
);
CREATE INDEX IF NOT EXISTS ix_offer_rejections_voucher ON offer_rejections (voucher_id);
""")


def downgrade() -> None:
    raise RuntimeError("224 wird nicht zurückgenommen – eine neue Migration korrigiert.")
