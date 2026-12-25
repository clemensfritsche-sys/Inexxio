"""Der Verkauf am Artikel (Produkte, Stufe 1): der Platz auf der Website und die Preisspanne. Neue, leere Tabelle.

280 bis 289 bleiben frei für Arbeit, die gleichzeitig läuft.

Revision ID: 290
Revises: 279
"""

import sqlalchemy as sa
from alembic import op

revision = "290"
down_revision = "279"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "article_sales",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("article_object_id", sa.BigInteger(), nullable=False),
        sa.Column("place", sa.String(60), nullable=True),
        sa.Column("price_from", sa.Numeric(14, 2), nullable=True),
        sa.Column("price_to", sa.Numeric(14, 2), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("article_object_id", name="article_sales_article_object_id_key"),
        sa.UniqueConstraint("place", name="article_sales_place_key"),
        sa.CheckConstraint("price_from > 0", name="ck_article_sales_from"),
        sa.CheckConstraint("price_to >= price_from", name="ck_article_sales_range"),
    )


def downgrade() -> None:
    op.drop_table("article_sales")
