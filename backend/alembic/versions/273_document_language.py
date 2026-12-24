"""``documents.language``: die Sprache eines Dokuments (de, fr, en, it).

Leer heisst Deutsch bzw. unbekannt (ein Scan): niemand muss sie angeben. Ein Papier aus unserer Vorlage trägt sie selbst
(``a4.written_in``); die vorhandenen sind alle deutsch und bleiben leer.

Revision ID: 273
Revises: 272
"""

from alembic import op

revision = "273"
down_revision = "270"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE documents ADD COLUMN language varchar(2), "
               "ADD CONSTRAINT ck_documents_language CHECK (language IN ('de', 'fr', 'en', 'it'))")


def downgrade() -> None:
    op.execute("ALTER TABLE documents DROP COLUMN language")
