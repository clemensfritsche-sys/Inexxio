"""Ein verlangtes Weglassen zurückziehen (Klickprüfung E11, 22.12.2026).

``order_deviations`` Art ``withdraw`` – sie zeigt auf das Weglassen eines Prüfpunkts (``refers_id``), je einmal, mit
Grund: wer es verlangte, zieht es zurück, oder die zweite Person lehnt es ab. Die Tabelle ist append-only – ohne eigene
Zeile liesse sich ein verlangtes Weglassen nur bestätigen, und die Aufgabe bliebe für immer offen.

Revision ID: 243
Revises: 242
"""

from alembic import op

revision = "243"
down_revision = "242"
branch_labels = None
depends_on = None

KINDS = "'early', 'drop', 'skip', 'other', 'adopt', 'keep', 'confirm', 'bill', 'included', 'proof'"


def _constraints(kinds: str, refers: str, others: str, reason: str) -> str:
    return f"""
ALTER TABLE order_deviations DROP CONSTRAINT IF EXISTS ck_order_deviations_kind;
ALTER TABLE order_deviations ADD CONSTRAINT ck_order_deviations_kind CHECK (kind IN ({kinds}));
ALTER TABLE order_deviations DROP CONSTRAINT IF EXISTS ck_order_deviations_refers;
ALTER TABLE order_deviations ADD CONSTRAINT ck_order_deviations_refers CHECK (
  ({refers} AND refers_id IS NOT NULL AND use_id IS NULL)
  OR (kind = 'bill' AND (refers_id IS NULL) <> (use_id IS NULL))
  OR (kind = 'included' AND use_id IS NOT NULL AND refers_id IS NULL)
  OR (kind NOT IN ({others}) AND refers_id IS NULL AND use_id IS NULL));
ALTER TABLE order_deviations DROP CONSTRAINT IF EXISTS ck_order_deviations_reason;
ALTER TABLE order_deviations ADD CONSTRAINT ck_order_deviations_reason
  CHECK (kind NOT IN ({reason}) OR length(btrim(coalesce(reason, ''))) > 0);
"""


def upgrade() -> None:
    op.execute(_constraints(f"{KINDS}, 'withdraw'", "kind IN ('confirm', 'withdraw')",
                            "'confirm', 'withdraw', 'bill', 'included'", "'drop', 'other', 'keep', 'withdraw'"))


def downgrade() -> None:
    op.execute(_constraints(KINDS, "kind = 'confirm'", "'confirm', 'bill', 'included'", "'drop', 'other', 'keep'"))
