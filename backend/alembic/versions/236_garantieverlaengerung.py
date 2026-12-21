"""E10b «Garantieverlängerung» (Änderungsakte U30, Expertenrunde 21.12.2026).

Eine Position kann die Garantie eines Stücks verlängern: ``warranty_piece_object_id`` (das Stück) und
``warranty_months`` (um wie viele Monate, 1–120) – beide oder keins. Die Regel (nur CH und LI, Steuercode normal,
das Stück im selben Auftrag und uns gehörend) steht in ``domain/warranty.extension_problem``.

Revision ID: 236
Revises: 235
"""

from alembic import op

revision = "236"
down_revision = "235"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE voucher_lines ADD COLUMN IF NOT EXISTS warranty_piece_object_id bigint;
ALTER TABLE voucher_lines ADD COLUMN IF NOT EXISTS warranty_months integer;
ALTER TABLE voucher_lines ADD CONSTRAINT ck_voucher_lines_warranty
  CHECK ((warranty_piece_object_id IS NULL) = (warranty_months IS NULL));
ALTER TABLE voucher_lines ADD CONSTRAINT ck_voucher_lines_warranty_months
  CHECK (warranty_months BETWEEN 1 AND 120);
CREATE INDEX IF NOT EXISTS ix_voucher_lines_warranty_piece ON voucher_lines (warranty_piece_object_id)
  WHERE warranty_piece_object_id IS NOT NULL;
""")


def downgrade() -> None:
    op.execute("""
DROP INDEX IF EXISTS ix_voucher_lines_warranty_piece;
ALTER TABLE voucher_lines DROP CONSTRAINT IF EXISTS ck_voucher_lines_warranty_months;
ALTER TABLE voucher_lines DROP CONSTRAINT IF EXISTS ck_voucher_lines_warranty;
ALTER TABLE voucher_lines DROP COLUMN IF EXISTS warranty_months;
ALTER TABLE voucher_lines DROP COLUMN IF EXISTS warranty_piece_object_id;
""")
