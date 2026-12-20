"""Die Offerte hält ihre AGB fest (Inhaber 20.12.2026).

Kein Papier hängt mehr AGB-Seiten an; die Offerte nennt die AGB in einem Satz mit Fassung und Link
auf ``/agb``. Welche Fassung galt, steht an der Offerte: ``offers.terms_document_id`` – das Dokument im
Feld ``company.agb`` der Gesellschaft bei der Freigabe (leer: sie hatte keine). Die Tabelle ist
append-only, die Zusage gilt genau einer Offerte – so belegt sie, welche AGB der Kunde annahm.

Revision ID: 220
Revises: 219
"""

from alembic import op

revision = "220"
down_revision = "219"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE offers
  ADD COLUMN IF NOT EXISTS terms_document_id bigint REFERENCES documents (id) ON DELETE RESTRICT;
""")


def downgrade() -> None:
    raise RuntimeError("220 lässt sich nicht zurückdrehen – die Offerte ist ein Beleg (R71).")
