"""Teile auf der Website (Produkte, Stufe 1): ein Regal trägt viele Artikel, dazu Satz, «Passt zu» und Übersetzungen.

Der Platz einer Wahl («heukran-bruecke») bleibt einem Artikel vorbehalten, ein Regal («teile-…») nicht.

Revision ID: 291
Revises: 290
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "291"
down_revision = "290"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("article_sales_place_key", "article_sales", type_="unique")
    op.create_index("ux_article_sales_place", "article_sales", ["place"], unique=True,
                    postgresql_where=sa.text("place NOT LIKE 'teile-%'"))
    op.add_column("article_sales", sa.Column("sentence", sa.String(120), nullable=True))
    op.add_column("article_sales", sa.Column("fits", sa.String(160), nullable=True))
    op.add_column("article_sales", sa.Column("translations", postgresql.JSONB(), nullable=False,
                                             server_default=sa.text("'{}'::jsonb")))


def downgrade() -> None:
    for column in ("translations", "fits", "sentence"):
        op.drop_column("article_sales", column)
    op.drop_index("ux_article_sales_place", table_name="article_sales")
    op.create_unique_constraint("article_sales_place_key", "article_sales", ["place"])
