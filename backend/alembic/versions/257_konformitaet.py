"""Konformität: die Mappe an einem Stück (22.12.2026).

``conformity_entries`` – je Eintrag die Antwort zu einem Punkt der Mappe (Einordnung, Angaben, Zeichnungen, Risikobeurteilung …),
append-only; je Punkt gilt die jüngste Zeile. ``company_settings.conformity_signer_function`` – die Funktion der Person, die
Konformitätserklärungen unterschreibt (Pflichtangabe, Verordnung (EU) 2023/1230, Anhang V Teil A Nr. 10).

Revision ID: 257
Revises: 256
"""

from alembic import op

revision = "257"
down_revision = "256"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE company_settings ADD COLUMN IF NOT EXISTS conformity_signer_function varchar(80);

CREATE TABLE IF NOT EXISTS conformity_entries (
  id bigserial PRIMARY KEY,
  piece_id bigint NOT NULL REFERENCES pieces (id) ON DELETE RESTRICT,
  point varchar(20) NOT NULL,
  value jsonb NOT NULL,
  confirmed boolean NOT NULL DEFAULT true,
  from_piece bigint,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_conformity_entries_piece ON conformity_entries (piece_id, point, id);
""")


def downgrade() -> None:
    op.execute("""
DROP TABLE IF EXISTS conformity_entries;
ALTER TABLE company_settings DROP COLUMN IF EXISTS conformity_signer_function;
""")
