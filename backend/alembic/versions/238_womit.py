"""E12 «Womit» (Bauplan E12; R11, R16, R18, R39, R40, R72).

* ``step_uses`` – was an einem «erledigt» (``step_facts``) genommen wurde: je «Womit» des Schritts (``use``, ab 0)
  und Quellstück eine Zeile – Material mit Menge (verbraucht, der Rest bleibt im Stück, R11), ein Betriebsmittel ohne
  Menge (belegt, nie verbraucht, R18); mit Scan oder ohne Scan mit Grund. append-only; zurückgenommen ist sie mit
  ihrer Tatsache (``step_facts`` «undone»), ohne eigene Zeile.
* ``order_deviations`` – ein Entscheid kann nun auch eine Entnahme betreffen (``use_id``): ``bill`` (verrechnet als
  Position) oder ``included`` («im Preis enthalten» bzw. «beigestellt»), je Entnahme genau einer.

«Womit» selbst steht im Inhalt der Fassung (``versions.content``) – keine Spalte. Rest, «steckt in» und «enthält» sind
abgeleitet.

Revision ID: 238
Revises: 237
"""

from alembic import op

revision = "238"
down_revision = "237"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE TABLE IF NOT EXISTS step_uses (
  id bigserial PRIMARY KEY,
  order_id bigint NOT NULL REFERENCES orders (id) ON DELETE RESTRICT,
  fact_id bigint NOT NULL REFERENCES step_facts (id) ON DELETE RESTRICT,
  use integer NOT NULL,
  piece_id bigint NOT NULL REFERENCES pieces (id) ON DELETE RESTRICT,
  quantity numeric(14, 3),
  scanned boolean NOT NULL DEFAULT false,
  reason text,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_step_uses_use CHECK (use >= 0),
  CONSTRAINT ck_step_uses_quantity CHECK (quantity IS NULL OR quantity > 0),
  CONSTRAINT ck_step_uses_reason CHECK (scanned OR quantity IS NULL OR length(btrim(coalesce(reason, ''))) > 0)
);
CREATE INDEX IF NOT EXISTS ix_step_uses_order ON step_uses (order_id, id);
CREATE INDEX IF NOT EXISTS ix_step_uses_piece ON step_uses (piece_id);
CREATE INDEX IF NOT EXISTS ix_step_uses_fact ON step_uses (fact_id);

ALTER TABLE order_deviations ADD COLUMN IF NOT EXISTS use_id bigint REFERENCES step_uses (id) ON DELETE RESTRICT;
ALTER TABLE order_deviations DROP CONSTRAINT IF EXISTS ck_order_deviations_kind;
ALTER TABLE order_deviations ADD CONSTRAINT ck_order_deviations_kind
  CHECK (kind IN ('early', 'drop', 'skip', 'other', 'adopt', 'keep', 'confirm', 'bill', 'included'));
ALTER TABLE order_deviations DROP CONSTRAINT IF EXISTS ck_order_deviations_refers;
ALTER TABLE order_deviations ADD CONSTRAINT ck_order_deviations_refers CHECK (
  (kind = 'confirm' AND refers_id IS NOT NULL AND use_id IS NULL)
  OR (kind = 'bill' AND (refers_id IS NULL) <> (use_id IS NULL))
  OR (kind = 'included' AND use_id IS NOT NULL AND refers_id IS NULL)
  OR (kind NOT IN ('confirm', 'bill', 'included') AND refers_id IS NULL AND use_id IS NULL));
CREATE UNIQUE INDEX IF NOT EXISTS uq_order_deviations_use ON order_deviations (use_id) WHERE use_id IS NOT NULL;
""")


def downgrade() -> None:
    op.execute("""
DROP INDEX IF EXISTS uq_order_deviations_use;
ALTER TABLE order_deviations DROP CONSTRAINT IF EXISTS ck_order_deviations_refers;
ALTER TABLE order_deviations ADD CONSTRAINT ck_order_deviations_refers
  CHECK ((kind IN ('confirm', 'bill')) = (refers_id IS NOT NULL));
ALTER TABLE order_deviations DROP CONSTRAINT IF EXISTS ck_order_deviations_kind;
ALTER TABLE order_deviations ADD CONSTRAINT ck_order_deviations_kind
  CHECK (kind IN ('early', 'drop', 'skip', 'other', 'adopt', 'keep', 'confirm', 'bill'));
ALTER TABLE order_deviations DROP COLUMN IF EXISTS use_id;
DROP TABLE IF EXISTS step_uses;
""")
