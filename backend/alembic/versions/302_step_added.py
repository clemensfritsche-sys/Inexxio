"""«Schritt dazu, nur hier» (U138): ein Schritt, der nur in diesem Auftrag gilt, ist eine Abweichung am Auftrag.

* ``order_deviations.kind`` – dazu ``added``; ``step`` ist seine feste Nummer (ab 1001, je Auftrag einmal).
* ``after_step`` – der Schritt, nach dem er steht (0: am Anfang); ``content`` – der Schritt selbst, in der Form eines Schritts der
  Vorlage. Zwei neue, leere Spalten; bestehende Zeilen ändern sich nicht.

Revision ID: 302
Revises: 301
"""

from alembic import op

revision = "302"
down_revision = "301"
branch_labels = None
depends_on = None

KINDS = "'early', 'drop', 'skip', 'other', 'adopt', 'keep', 'confirm', 'bill', 'included', 'proof', 'withdraw'"


def upgrade() -> None:
    op.execute(f"""
ALTER TABLE order_deviations ADD COLUMN IF NOT EXISTS after_step integer;
ALTER TABLE order_deviations ADD COLUMN IF NOT EXISTS content jsonb;
ALTER TABLE order_deviations DROP CONSTRAINT IF EXISTS ck_order_deviations_kind;
ALTER TABLE order_deviations ADD CONSTRAINT ck_order_deviations_kind CHECK (kind IN ({KINDS}, 'added'));
ALTER TABLE order_deviations DROP CONSTRAINT IF EXISTS ck_order_deviations_reason;
ALTER TABLE order_deviations ADD CONSTRAINT ck_order_deviations_reason CHECK (
    kind NOT IN ('drop', 'other', 'keep', 'withdraw', 'added') OR length(btrim(coalesce(reason, ''))) > 0);
ALTER TABLE order_deviations DROP CONSTRAINT IF EXISTS ck_order_deviations_added;
ALTER TABLE order_deviations ADD CONSTRAINT ck_order_deviations_added CHECK (
    (kind = 'added') = (content IS NOT NULL) AND (kind = 'added') = (after_step IS NOT NULL)
    AND (kind <> 'added' OR (step IS NOT NULL AND step > 1000 AND after_step >= 0)));
CREATE UNIQUE INDEX IF NOT EXISTS uq_order_deviations_added ON order_deviations (order_id, step) WHERE kind = 'added';
""")


def downgrade() -> None:
    op.execute(f"""
DROP INDEX IF EXISTS uq_order_deviations_added;
ALTER TABLE order_deviations DROP CONSTRAINT IF EXISTS ck_order_deviations_added;
ALTER TABLE order_deviations DROP CONSTRAINT IF EXISTS ck_order_deviations_reason;
ALTER TABLE order_deviations ADD CONSTRAINT ck_order_deviations_reason CHECK (
    kind NOT IN ('drop', 'other', 'keep', 'withdraw') OR length(btrim(coalesce(reason, ''))) > 0);
ALTER TABLE order_deviations DROP CONSTRAINT IF EXISTS ck_order_deviations_kind;
ALTER TABLE order_deviations ADD CONSTRAINT ck_order_deviations_kind CHECK (kind IN ({KINDS}));
ALTER TABLE order_deviations DROP COLUMN IF EXISTS content;
ALTER TABLE order_deviations DROP COLUMN IF EXISTS after_step;
""")
