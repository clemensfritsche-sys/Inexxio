"""Ein Dokument wird ersetzt wie ein Artikel: die eine Angabe ``replaced_by_id`` (alt → neu),
gesetzt mit der Freigabe des Nachfolgers. «Inaktiv» ist ihre Bedeutung, keine eigene Spalte.

Revision ID: 197
Revises: 196
"""

from alembic import op

revision = "197"
down_revision = "196"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE documents ADD COLUMN replaced_by_id bigint")
    op.execute("CREATE INDEX ix_documents_replaced_by_id ON documents (replaced_by_id)")
    op.execute("ALTER TABLE documents ADD CONSTRAINT fk_documents_replaced_by FOREIGN KEY "
               "(replaced_by_id) REFERENCES objects(object_id) ON DELETE SET NULL")


def downgrade() -> None:
    op.execute("ALTER TABLE documents DROP COLUMN replaced_by_id")
