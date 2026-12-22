"""Buchhaltung 4: der Jahresabschluss (22.12.2026).

``year_entries`` – je Punkt oder Zeile des Jahresabschlusses ein Entscheid, append-only (ändern = eine neue Zeile mit
``replaces_id``). Die Buchungen daraus sind abgeleitet und stehen neben den festgeschriebenen Monaten. Das erste Geschäftsjahr einer
Gesellschaft darf länger sein als ein Kalenderjahr (``company_settings.first_year_start`` · ``first_year_end``).

Revision ID: 255
Revises: 254
"""

from alembic import op

revision = "255"
down_revision = "254"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE company_settings ADD COLUMN IF NOT EXISTS first_year_start date;
ALTER TABLE company_settings ADD COLUMN IF NOT EXISTS first_year_end date;

CREATE TABLE IF NOT EXISTS year_entries (
  id bigserial PRIMARY KEY,
  company_object_id bigint NOT NULL,
  year smallint NOT NULL,
  item varchar(20) NOT NULL,
  ref varchar(40),
  amount numeric(14, 2) NOT NULL,
  debit smallint,
  credit smallint,
  back boolean NOT NULL DEFAULT false,
  reason varchar(300) NOT NULL DEFAULT '',
  data jsonb NOT NULL DEFAULT '{}'::jsonb,
  replaces_id bigint REFERENCES year_entries (id) ON DELETE RESTRICT,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_year_entries_year CHECK (year BETWEEN 2026 AND 2100)
);
CREATE INDEX IF NOT EXISTS ix_year_entries_company ON year_entries (company_object_id, year);
CREATE UNIQUE INDEX IF NOT EXISTS uq_year_entries_replaces ON year_entries (replaces_id);
""")


def downgrade() -> None:
    op.execute("""
DROP TABLE IF EXISTS year_entries;
ALTER TABLE company_settings DROP COLUMN IF EXISTS first_year_start;
ALTER TABLE company_settings DROP COLUMN IF EXISTS first_year_end;
""")
