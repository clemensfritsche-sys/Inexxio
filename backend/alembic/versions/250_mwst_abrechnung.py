"""Die MWST-Abrechnung (Buchhaltung 1a, 22.12.2026): was von Hand dazukommt, und die Steuer einer Spesenquittung.

* ``vat_entries`` – Ziffer 410 (Einlageentsteuerung), 415 (Vorsteuerkorrektur), 420 (Vorsteuerkürzung) je Gesellschaft und
  Quartal, mit Grund und Beleg; append-only, eine Rücknahme ist eine Gegenzeile (``voids_id``, höchstens eine).
* ``pay_lines.vat`` – die MWST auf einer bestätigten Spesenquittung (Vorsteuer, Ziffer 405); leer = keine.

Alles Übrige der Abrechnung ist abgeleitet und wird nie gespeichert.

Revision ID: 250
Revises: 249
"""

from alembic import op

revision = "250"
down_revision = "249"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE TABLE IF NOT EXISTS vat_entries (
  id bigserial PRIMARY KEY,
  company_object_id bigint NOT NULL,
  quarter date NOT NULL,
  box varchar(3) NOT NULL,
  amount numeric(14, 2) NOT NULL,
  reason varchar(200) NOT NULL,
  document_id bigint REFERENCES documents (id) ON DELETE RESTRICT,
  voids_id bigint REFERENCES vat_entries (id) ON DELETE RESTRICT,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_vat_entries_box CHECK (box IN ('410', '415', '420')),
  CONSTRAINT ck_vat_entries_amount CHECK (amount > 0),
  CONSTRAINT ck_vat_entries_reason CHECK (length(btrim(reason)) > 0),
  CONSTRAINT ck_vat_entries_paper CHECK (voids_id IS NOT NULL OR document_id IS NOT NULL),
  CONSTRAINT ck_vat_entries_quarter CHECK (extract(day FROM quarter) = 1 AND extract(month FROM quarter) IN (1, 4, 7, 10))
);
CREATE INDEX IF NOT EXISTS ix_vat_entries_company_quarter ON vat_entries (company_object_id, quarter);
CREATE UNIQUE INDEX IF NOT EXISTS uq_vat_entries_voids ON vat_entries (voids_id) WHERE voids_id IS NOT NULL;
ALTER TABLE pay_lines ADD COLUMN IF NOT EXISTS vat numeric(12, 2);
ALTER TABLE pay_lines ADD CONSTRAINT ck_pay_lines_vat CHECK (vat IS NULL OR (art = 'expenses' AND vat > 0 AND vat < amount));
""")


def downgrade() -> None:
    op.execute("""
ALTER TABLE pay_lines DROP CONSTRAINT IF EXISTS ck_pay_lines_vat;
ALTER TABLE pay_lines DROP COLUMN IF EXISTS vat;
DROP TABLE IF EXISTS vat_entries;
""")
