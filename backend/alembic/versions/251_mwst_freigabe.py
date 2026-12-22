"""Die MWST-Abrechnung freigeben (Buchhaltung 1b, 22.12.2026).

``vat_releases`` – je Freigabe eines Quartals eine Zeile: die Zahlen, wie sie freigegeben wurden, ihre Prüfsumme und die Datei
für die ESTV; append-only, eine neue Fassung ist eine neue Zeile (``n``). «Eingereicht» ist ein Ereignis im Log
(``vat.submitted``).

Revision ID: 251
Revises: 250
"""

from alembic import op

revision = "251"
down_revision = "250"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE TABLE IF NOT EXISTS vat_releases (
  id bigserial PRIMARY KEY,
  company_object_id bigint NOT NULL,
  quarter date NOT NULL,
  n integer NOT NULL,
  correction boolean NOT NULL,
  payable numeric(14, 2) NOT NULL,
  data jsonb NOT NULL,
  checksum varchar(64) NOT NULL,
  document_id bigint NOT NULL REFERENCES documents (id) ON DELETE RESTRICT,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_vat_releases_n CHECK (n >= 1),
  CONSTRAINT ck_vat_releases_quarter CHECK (extract(day FROM quarter) = 1 AND extract(month FROM quarter) IN (1, 4, 7, 10)),
  CONSTRAINT uq_vat_releases_n UNIQUE (company_object_id, quarter, n)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_vat_releases_document ON vat_releases (document_id);
""")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS vat_releases;")
