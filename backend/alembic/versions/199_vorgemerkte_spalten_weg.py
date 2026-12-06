"""Die vorgemerkten Spalten fallen (Zwei-Deploy-Regel): ``articles.cad_url`` (entmappt mit
6b8c4d15 – die Verbindung zu Onshape steht im Log), ``articles.supplier_article_number`` und
``voucher_quotes.link`` (entmappt 12.11.2026).

Revision ID: 199
Revises: 198
"""

from alembic import op

revision = "199"
down_revision = "198"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE articles DROP COLUMN IF EXISTS cad_url")
    op.execute("ALTER TABLE articles DROP COLUMN IF EXISTS supplier_article_number")
    op.execute("ALTER TABLE voucher_quotes DROP COLUMN IF EXISTS link")


def downgrade() -> None:
    op.execute("ALTER TABLE articles ADD COLUMN cad_url varchar(500)")
    op.execute("ALTER TABLE articles ADD COLUMN supplier_article_number varchar(100)")
    op.execute("ALTER TABLE voucher_quotes ADD COLUMN link varchar(500)")
