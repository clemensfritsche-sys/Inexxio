"""E14 «Termine, Woche, Fristen, gehört zu, Kosten, Ausbau» (Bauplan E14; R11, R16, R46, R52–R56).

* ``step_dates`` – der Termin eines Schritts im Auftrag (R52): ein Tag oder von–bis, Personen freiwillig. append-only,
  der jüngste je Schritt gilt; ohne Tag = entfernt.
* ``orders.deadline_document_id`` – die Frist, für die der Auftrag gestartet wurde (R54): solange er läuft, ruht sie.
* ``articles.deadline_template_id`` · ``deadline_lead_days`` · ``check_meter`` – womit eine Frist startet, wie lange
  vorher sie sich meldet, und das Prüfintervall am Zähler (R55).
* ``piece_removals`` und Herkunft ``removed`` – der Ausbau (W15): was aus welchem Gerät kam und wem es gehört.
* ``piece_assets`` · ``asset_bookings`` und das Geldereignis ``depreciation`` – die Abschreibung je Stück; mit
  «abgeschlossen bis» eingefroren. Die Angaben am Artikel (aktiviert, Wert, Datum, Beleg) fallen weg (Mapping; die
  Spalten im Folge-Deploy).

Revision ID: 240
Revises: 239
"""

from alembic import op

revision = "240"
down_revision = "239"
branch_labels = None
depends_on = None

_MONEY_KINDS = ("'invoice', 'deposit', 'partial', 'final', 'credit', 'fee', 'payment', 'refund', 'writeoff', "
                "'overpayment', 'offset', 'supplier_invoice', 'import', 'payroll', 'payment_file', 'expenses'")
_ORIGINS = "'supplier', 'customer', 'found', 'made', 'split'"


def upgrade() -> None:
    op.execute(f"""
CREATE TABLE IF NOT EXISTS step_dates (
  id bigserial PRIMARY KEY,
  order_id bigint NOT NULL REFERENCES orders (id) ON DELETE RESTRICT,
  step integer NOT NULL,
  day date,
  until date,
  people bigint[] NOT NULL DEFAULT '{{}}',
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_step_dates_step CHECK (step >= 1),
  CONSTRAINT ck_step_dates_span CHECK (until IS NULL OR (day IS NOT NULL AND until > day)),
  CONSTRAINT ck_step_dates_people CHECK (day IS NOT NULL OR cardinality(people) = 0)
);
CREATE INDEX IF NOT EXISTS ix_step_dates_order ON step_dates (order_id, step, id);
CREATE INDEX IF NOT EXISTS ix_step_dates_day ON step_dates (day);

ALTER TABLE orders ADD COLUMN IF NOT EXISTS deadline_document_id bigint REFERENCES documents (id) ON DELETE RESTRICT;
CREATE INDEX IF NOT EXISTS ix_orders_deadline ON orders (deadline_document_id) WHERE deadline_document_id IS NOT NULL;

ALTER TABLE articles ADD COLUMN IF NOT EXISTS deadline_template_id bigint;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS deadline_lead_days integer;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS check_meter integer;
ALTER TABLE articles ADD CONSTRAINT ck_articles_lead_days
  CHECK (deadline_lead_days IS NULL OR deadline_lead_days BETWEEN 0 AND 365);
ALTER TABLE articles ADD CONSTRAINT ck_articles_check_meter
  CHECK (check_meter IS NULL OR check_meter BETWEEN 1 AND 1000000);

ALTER TABLE pieces DROP CONSTRAINT IF EXISTS ck_pieces_origin;
ALTER TABLE pieces ADD CONSTRAINT ck_pieces_origin CHECK (origin IN ({_ORIGINS}, 'removed'));

CREATE TABLE IF NOT EXISTS piece_removals (
  id bigserial PRIMARY KEY,
  order_id bigint NOT NULL REFERENCES orders (id) ON DELETE RESTRICT,
  carrier_id bigint NOT NULL REFERENCES pieces (id) ON DELETE RESTRICT,
  piece_id bigint NOT NULL REFERENCES pieces (id) ON DELETE RESTRICT,
  use_id bigint REFERENCES step_uses (id) ON DELETE RESTRICT,
  quantity numeric(14, 3) NOT NULL,
  ours boolean NOT NULL,
  returned boolean NOT NULL DEFAULT false,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_piece_removals_quantity CHECK (quantity > 0),
  CONSTRAINT ck_piece_removals_self CHECK (carrier_id <> piece_id),
  CONSTRAINT ck_piece_removals_returned CHECK (NOT returned OR use_id IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS ix_piece_removals_order ON piece_removals (order_id);
CREATE INDEX IF NOT EXISTS ix_piece_removals_carrier ON piece_removals (carrier_id);
CREATE INDEX IF NOT EXISTS ix_piece_removals_piece ON piece_removals (piece_id);
CREATE INDEX IF NOT EXISTS ix_piece_removals_use ON piece_removals (use_id) WHERE use_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS piece_assets (
  id bigserial PRIMARY KEY,
  piece_id bigint NOT NULL REFERENCES pieces (id) ON DELETE RESTRICT,
  kind varchar(8) NOT NULL,
  asset_class varchar(16),
  day date NOT NULL,
  value numeric(14, 2) NOT NULL,
  rate numeric(5, 2),
  opening numeric(14, 2),
  reason text,
  replaces_id bigint REFERENCES piece_assets (id) ON DELETE RESTRICT,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_piece_assets_kind CHECK (kind IN ('in', 'out', 'void')),
  CONSTRAINT ck_piece_assets_in CHECK (kind <> 'in' OR (asset_class IS NOT NULL AND rate > 0 AND value > 0)),
  CONSTRAINT ck_piece_assets_void CHECK (kind <> 'void' OR replaces_id IS NOT NULL),
  CONSTRAINT ck_piece_assets_value CHECK (value >= 0 AND (opening IS NULL OR opening BETWEEN 0 AND value))
);
CREATE INDEX IF NOT EXISTS ix_piece_assets_piece ON piece_assets (piece_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_piece_assets_replaces ON piece_assets (replaces_id) WHERE replaces_id IS NOT NULL;

ALTER TABLE money_events DROP CONSTRAINT IF EXISTS money_events_kind_check;
ALTER TABLE money_events ADD CONSTRAINT money_events_kind_check CHECK (kind IN ({_MONEY_KINDS}, 'depreciation'));

CREATE TABLE IF NOT EXISTS asset_bookings (
  id bigserial PRIMARY KEY,
  money_event_id bigint NOT NULL REFERENCES money_events (id) ON DELETE RESTRICT,
  piece_id bigint NOT NULL REFERENCES pieces (id) ON DELETE RESTRICT,
  depreciation numeric(14, 2) NOT NULL,
  retired numeric(14, 2) NOT NULL DEFAULT 0,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT uq_asset_bookings UNIQUE (money_event_id, piece_id)
);
CREATE INDEX IF NOT EXISTS ix_asset_bookings_piece ON asset_bookings (piece_id);

UPDATE document_refs SET field = NULL WHERE field = 'article.purchase';
""")


def downgrade() -> None:
    op.execute(f"""
DROP TABLE IF EXISTS asset_bookings;
ALTER TABLE money_events DROP CONSTRAINT IF EXISTS money_events_kind_check;
ALTER TABLE money_events ADD CONSTRAINT money_events_kind_check CHECK (kind IN ({_MONEY_KINDS}));
DROP TABLE IF EXISTS piece_assets;
DROP TABLE IF EXISTS piece_removals;
ALTER TABLE pieces DROP CONSTRAINT IF EXISTS ck_pieces_origin;
ALTER TABLE pieces ADD CONSTRAINT ck_pieces_origin CHECK (origin IN ({_ORIGINS}));
ALTER TABLE articles DROP CONSTRAINT IF EXISTS ck_articles_check_meter;
ALTER TABLE articles DROP CONSTRAINT IF EXISTS ck_articles_lead_days;
ALTER TABLE articles DROP COLUMN IF EXISTS check_meter;
ALTER TABLE articles DROP COLUMN IF EXISTS deadline_lead_days;
ALTER TABLE articles DROP COLUMN IF EXISTS deadline_template_id;
DROP INDEX IF EXISTS ix_orders_deadline;
ALTER TABLE orders DROP COLUMN IF EXISTS deadline_document_id;
DROP TABLE IF EXISTS step_dates;
""")
