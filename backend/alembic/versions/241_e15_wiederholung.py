"""Neubau E15: Wiederholung – Lieferabo und Miete (R73–R76; Zielbild 6.5, 6.6; Soll ``e15-wiederholung-miete.md``).

- ``order_loops`` – die Wiederholung an der Wurzel ihrer Kette (append-only, Trigger beim Start aus ``domain/log``): Takt,
  erster Termin, Ende, Miete ja oder nein; «Kündigen zum» ist eine neue Zeile.
- ``orders.loop_order_id`` · ``loop_on`` · ``loop_to`` – aus welcher Kette und für welchen Termin ein Auftrag entstand;
  je Kette und Termin höchstens einer (``uq_orders_loop``, R74). ``loop_to`` trägt nur eine Mietperiode.

Der Steuercode ``rent`` und die Einheit «Monat» stehen im Code (``domain/money``), nicht in der Datenbank.
"""

from alembic import op

revision = "241"
down_revision = "240"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE TABLE IF NOT EXISTS order_loops (
  id bigserial PRIMARY KEY,
  order_id bigint NOT NULL REFERENCES orders (id) ON DELETE RESTRICT,
  every varchar(8) NOT NULL,
  first_on date NOT NULL,
  until date,
  rent boolean NOT NULL,
  reason text,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_order_loops_every CHECK (every IN ('week', 'month', 'quarter', 'half', 'year')),
  CONSTRAINT ck_order_loops_until CHECK (until IS NULL OR until >= first_on)
);
CREATE INDEX IF NOT EXISTS ix_order_loops_order ON order_loops (order_id, id);

ALTER TABLE orders ADD COLUMN IF NOT EXISTS loop_order_id bigint REFERENCES orders (id) ON DELETE RESTRICT;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS loop_on date;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS loop_to date;
ALTER TABLE orders ADD CONSTRAINT ck_orders_loop CHECK ((loop_order_id IS NULL) = (loop_on IS NULL));
ALTER TABLE orders ADD CONSTRAINT ck_orders_loop_to CHECK (loop_to IS NULL OR (loop_on IS NOT NULL AND loop_to >= loop_on));
ALTER TABLE orders ADD CONSTRAINT ck_orders_loop_self CHECK (loop_order_id IS NULL OR loop_order_id <> id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_orders_loop ON orders (loop_order_id, loop_on) WHERE loop_order_id IS NOT NULL;
""")


def downgrade() -> None:
    op.execute("""
DROP INDEX IF EXISTS uq_orders_loop;
ALTER TABLE orders DROP CONSTRAINT IF EXISTS ck_orders_loop_self;
ALTER TABLE orders DROP CONSTRAINT IF EXISTS ck_orders_loop_to;
ALTER TABLE orders DROP CONSTRAINT IF EXISTS ck_orders_loop;
ALTER TABLE orders DROP COLUMN IF EXISTS loop_to;
ALTER TABLE orders DROP COLUMN IF EXISTS loop_on;
ALTER TABLE orders DROP COLUMN IF EXISTS loop_order_id;
DROP TABLE IF EXISTS order_loops;
""")
