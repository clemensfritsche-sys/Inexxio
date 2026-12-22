"""Eine Lieferantenrechnung über mehrere Aufträge (22.12.2026).

``voucher_lines.order_id`` – zu welchem Auftrag die Position einer Lieferantenrechnung gehört; leer: zu dem ihres Belegs.

Revision ID: 258
Revises: 257
"""

from alembic import op

revision = "258"
down_revision = "257"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE voucher_lines ADD COLUMN IF NOT EXISTS order_id bigint
  CONSTRAINT voucher_lines_order_id_fkey REFERENCES orders (id) ON DELETE RESTRICT;
CREATE INDEX IF NOT EXISTS ix_voucher_lines_order ON voucher_lines (order_id) WHERE order_id IS NOT NULL;
""")


def downgrade() -> None:
    raise RuntimeError("258 lässt sich nicht zurückdrehen – Rückfall ist die Revision davor.")
