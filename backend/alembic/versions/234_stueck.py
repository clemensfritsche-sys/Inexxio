"""E9 «Stück, Ort, Lager» (Bauplan E9; R2, R6–R8, R12–R15, R17, R18, R25, R27; Tor T12).

* ``pieces`` – das Stück: eigene Objektnummer (R2, kein Suffix), Artikel und Fassung, nach der es entstand (R25),
  Inhalt beim Entstehen, Los, Herkunft (vom Lieferanten · vom Kunden · gefunden), die Gesellschaft, der es gehört bzw.
  bei der es liegt, die Partei (Lieferant oder Kunde), die Belegzeile des Einstands (E6), der Grund (gefunden).
  append-only (Trigger beim Start aus ``domain/log.APPEND_ONLY``).
* ``piece_moves`` – jeder Ort ist eine Zeile (R13): wer das Stück hält (ein Stück, eine Person, eine Firma), ob mit
  Ziel-Scan. append-only; der Ort jetzt ist die jüngste Zeile.
* ``piece_marks`` – die zwei gespeicherten Zustände (R6): gesperrt (mit Grund) · aufgehoben · verschrottet. append-only.
* ``order_pieces`` – ein Stück in einem Auftrag; in höchstens einem laufenden (R8, partieller eindeutiger Index).
* Der Trigger ``piece_final`` (R7): nach «verschrottet» entsteht an diesem Stück nichts mehr – kein Ort, keine
  Sperre, kein Auftrag.

Revision ID: 234
Revises: 233
"""

from alembic import op

revision = "234"
down_revision = "233"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE TABLE IF NOT EXISTS pieces (
  id bigserial PRIMARY KEY,
  object_id bigint NOT NULL UNIQUE,
  article_object_id bigint NOT NULL,
  version_n integer NOT NULL,
  content numeric(14, 3) NOT NULL,
  lot varchar(100),
  origin varchar(10) NOT NULL,
  company_object_id bigint NOT NULL,
  party_object_id bigint,
  voucher_line_id bigint REFERENCES voucher_lines (id) ON DELETE RESTRICT,
  reason text,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_pieces_content CHECK (content > 0),
  CONSTRAINT ck_pieces_version CHECK (version_n >= 1),
  CONSTRAINT ck_pieces_origin CHECK (origin IN ('supplier', 'customer', 'found')),
  CONSTRAINT ck_pieces_found_reason CHECK (origin <> 'found' OR length(btrim(coalesce(reason, ''))) > 0),
  CONSTRAINT ck_pieces_customer_party CHECK (origin <> 'customer' OR party_object_id IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS ix_pieces_article ON pieces (article_object_id);
CREATE INDEX IF NOT EXISTS ix_pieces_line ON pieces (voucher_line_id);

CREATE TABLE IF NOT EXISTS piece_moves (
  id bigserial PRIMARY KEY,
  piece_id bigint NOT NULL REFERENCES pieces (id) ON DELETE RESTRICT,
  holder_object_id bigint NOT NULL,
  scanned boolean NOT NULL DEFAULT false,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_piece_moves_piece ON piece_moves (piece_id, id);
CREATE INDEX IF NOT EXISTS ix_piece_moves_holder ON piece_moves (holder_object_id);

CREATE TABLE IF NOT EXISTS piece_marks (
  id bigserial PRIMARY KEY,
  piece_id bigint NOT NULL REFERENCES pieces (id) ON DELETE RESTRICT,
  kind varchar(10) NOT NULL,
  reason text NOT NULL,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_piece_marks_kind CHECK (kind IN ('blocked', 'released', 'scrapped')),
  CONSTRAINT ck_piece_marks_reason CHECK (length(btrim(reason)) > 0)
);
CREATE INDEX IF NOT EXISTS ix_piece_marks_piece ON piece_marks (piece_id, id);

CREATE TABLE IF NOT EXISTS order_pieces (
  id bigserial PRIMARY KEY,
  order_id bigint NOT NULL REFERENCES orders (id) ON DELETE RESTRICT,
  piece_id bigint NOT NULL REFERENCES pieces (id) ON DELETE RESTRICT,
  reason text,
  created_by bigint,
  released_at timestamp with time zone,
  released_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_order_pieces_running ON order_pieces (piece_id) WHERE released_at IS NULL;
CREATE INDEX IF NOT EXISTS ix_order_pieces_order ON order_pieces (order_id);

CREATE OR REPLACE FUNCTION piece_final() RETURNS trigger AS $fn$
BEGIN
  IF EXISTS (SELECT 1 FROM piece_marks WHERE piece_id = NEW.piece_id AND kind = 'scrapped') THEN
    RAISE EXCEPTION 'Das Stück ist verschrottet – an ihm entsteht nichts mehr.' USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END; $fn$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_piece_moves_final ON piece_moves;
CREATE TRIGGER trg_piece_moves_final BEFORE INSERT ON piece_moves FOR EACH ROW EXECUTE FUNCTION piece_final();
DROP TRIGGER IF EXISTS trg_piece_marks_final ON piece_marks;
CREATE TRIGGER trg_piece_marks_final BEFORE INSERT ON piece_marks FOR EACH ROW EXECUTE FUNCTION piece_final();
DROP TRIGGER IF EXISTS trg_order_pieces_final ON order_pieces;
CREATE TRIGGER trg_order_pieces_final BEFORE INSERT ON order_pieces FOR EACH ROW EXECUTE FUNCTION piece_final();
""")


def downgrade() -> None:
    raise RuntimeError("234 wird nicht zurückgenommen – eine neue Migration korrigiert.")
