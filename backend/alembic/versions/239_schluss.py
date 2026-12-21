"""E13 «Schluss als Tor» (Bauplan E13; R15, R26, R27, R41–R48, R62; T5, T6, T7, T10).

* ``order_finishes`` – der Schluss je Stück (bzw. je Auftrag ohne Stück): gut → Lager oder Kunde, gesperrt → bleibt
  oder zurück zum Kunden; der Tag ist bei «zum Kunden» das Lieferdatum. append-only, Zurücknehmen = neue Zeile.
* ``voucher_line_pieces`` – die Stücke an einer Position (R62): nur gut zum Kunden geliefert, nie gesperrt.
* ``voucher_lines.claim_piece_object_id`` – der Garantiefall: das Ursprungs-Stück einer Position «Garantie».
* ``documents.valid_until`` – «gültig bis», eine Angabe am Dokument (R47, ab E14 auch Fristen).
* ``company_settings.proof_skills`` – die Fähigkeiten mit Nachweis (Fähigkeit + Dokumentart, R47);
  ``conformity_signer_object_id`` – wer die Konformitätserklärung unterschreibt (R43, leer = der Admin).
* ``pieces.parent_id`` und Herkunft ``split`` – ein Teil eines Stücks (Verkauf ab Lager, R11).
* ``order_deviations`` Art ``proof`` – «ohne Nachweis gemacht – geprüft» an einem «erledigt» (R47).

Revision ID: 239
Revises: 238
"""

from alembic import op

revision = "239"
down_revision = "238"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE TABLE IF NOT EXISTS order_finishes (
  id bigserial PRIMARY KEY,
  order_id bigint NOT NULL REFERENCES orders (id) ON DELETE RESTRICT,
  piece_id bigint REFERENCES pieces (id) ON DELETE RESTRICT,
  outcome varchar(10) NOT NULL,
  target varchar(10) NOT NULL,
  holder_object_id bigint,
  day date NOT NULL,
  scanned boolean NOT NULL DEFAULT false,
  reason text,
  undoes_id bigint REFERENCES order_finishes (id) ON DELETE RESTRICT,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_order_finishes_outcome CHECK (outcome IN ('good', 'blocked', 'undone')),
  CONSTRAINT ck_order_finishes_target CHECK (target IN ('stock', 'customer', 'stay', 'back', 'none')),
  CONSTRAINT ck_order_finishes_undo CHECK ((outcome = 'undone') = (undoes_id IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS ix_order_finishes_order ON order_finishes (order_id, id);
CREATE INDEX IF NOT EXISTS ix_order_finishes_piece ON order_finishes (piece_id);

CREATE TABLE IF NOT EXISTS voucher_line_pieces (
  id bigserial PRIMARY KEY,
  line_id bigint NOT NULL REFERENCES voucher_lines (id) ON DELETE RESTRICT,
  piece_id bigint NOT NULL REFERENCES pieces (id) ON DELETE RESTRICT,
  created_by bigint,
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_voucher_line_pieces ON voucher_line_pieces (line_id, piece_id)
  WHERE is_active;
CREATE INDEX IF NOT EXISTS ix_voucher_line_pieces_piece ON voucher_line_pieces (piece_id);

ALTER TABLE voucher_lines ADD COLUMN IF NOT EXISTS claim_piece_object_id bigint;
CREATE INDEX IF NOT EXISTS ix_voucher_lines_claim_piece ON voucher_lines (claim_piece_object_id)
  WHERE claim_piece_object_id IS NOT NULL;

ALTER TABLE documents ADD COLUMN IF NOT EXISTS valid_until date;

ALTER TABLE company_settings ADD COLUMN IF NOT EXISTS proof_skills jsonb;
ALTER TABLE company_settings ADD COLUMN IF NOT EXISTS conformity_signer_object_id bigint;

ALTER TABLE pieces ADD COLUMN IF NOT EXISTS parent_id bigint REFERENCES pieces (id) ON DELETE RESTRICT;
ALTER TABLE pieces DROP CONSTRAINT IF EXISTS ck_pieces_origin;
ALTER TABLE pieces ADD CONSTRAINT ck_pieces_origin CHECK (origin IN ('supplier', 'customer', 'found', 'made', 'split'));
ALTER TABLE pieces ADD CONSTRAINT ck_pieces_split CHECK ((origin = 'split') = (parent_id IS NOT NULL));
CREATE INDEX IF NOT EXISTS ix_pieces_parent ON pieces (parent_id) WHERE parent_id IS NOT NULL;

ALTER TABLE order_deviations DROP CONSTRAINT IF EXISTS ck_order_deviations_kind;
ALTER TABLE order_deviations ADD CONSTRAINT ck_order_deviations_kind
  CHECK (kind IN ('early', 'drop', 'skip', 'other', 'adopt', 'keep', 'confirm', 'bill', 'included', 'proof'));
ALTER TABLE order_deviations ADD CONSTRAINT ck_order_deviations_proof CHECK (kind <> 'proof' OR fact_id IS NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS uq_order_deviations_proof ON order_deviations (fact_id) WHERE kind = 'proof';
""")


def downgrade() -> None:
    op.execute("""
DROP INDEX IF EXISTS uq_order_deviations_proof;
ALTER TABLE order_deviations DROP CONSTRAINT IF EXISTS ck_order_deviations_proof;
ALTER TABLE order_deviations DROP CONSTRAINT IF EXISTS ck_order_deviations_kind;
ALTER TABLE order_deviations ADD CONSTRAINT ck_order_deviations_kind
  CHECK (kind IN ('early', 'drop', 'skip', 'other', 'adopt', 'keep', 'confirm', 'bill', 'included'));
DROP INDEX IF EXISTS ix_pieces_parent;
ALTER TABLE pieces DROP CONSTRAINT IF EXISTS ck_pieces_split;
ALTER TABLE pieces DROP CONSTRAINT IF EXISTS ck_pieces_origin;
ALTER TABLE pieces ADD CONSTRAINT ck_pieces_origin CHECK (origin IN ('supplier', 'customer', 'found', 'made'));
ALTER TABLE pieces DROP COLUMN IF EXISTS parent_id;
ALTER TABLE company_settings DROP COLUMN IF EXISTS conformity_signer_object_id;
ALTER TABLE company_settings DROP COLUMN IF EXISTS proof_skills;
ALTER TABLE documents DROP COLUMN IF EXISTS valid_until;
DROP INDEX IF EXISTS ix_voucher_lines_claim_piece;
ALTER TABLE voucher_lines DROP COLUMN IF EXISTS claim_piece_object_id;
DROP TABLE IF EXISTS voucher_line_pieces;
DROP TABLE IF EXISTS order_finishes;
""")
