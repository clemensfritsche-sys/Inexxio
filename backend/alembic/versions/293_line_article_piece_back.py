"""Die Position kennt ihren Artikel, und ein verkauftes Stück kann zurückkommen (Produkte, Stufe 2).

* ``voucher_lines.article_object_id`` – welcher Artikel verkauft ist (freiwillig, nur an einer Ware).
* ``order_finishes.outcome = 'returned'`` – das gelieferte Stück ist zurückgenommen: eine neue Zeile, nie eine Änderung.

Revision ID: 293
Revises: 292
"""

import sqlalchemy as sa
from alembic import op

revision = "293"
down_revision = "292"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("voucher_lines", sa.Column("article_object_id", sa.BigInteger(), nullable=True))
    op.drop_constraint("ck_order_finishes_outcome", "order_finishes")
    op.create_check_constraint("ck_order_finishes_outcome", "order_finishes",
                               "outcome IN ('good', 'blocked', 'undone', 'returned')")


def downgrade() -> None:
    op.drop_constraint("ck_order_finishes_outcome", "order_finishes")
    op.create_check_constraint("ck_order_finishes_outcome", "order_finishes",
                               "outcome IN ('good', 'blocked', 'undone')")
    op.drop_column("voucher_lines", "article_object_id")
