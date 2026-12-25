"""Umlagern mit Grund: warum ein Stück zum Kunden ging, obwohl im Auftrag noch etwas offen war. Nichts wird nachgefüllt.

Revision ID: 276
Revises: 275
"""

import sqlalchemy as sa
from alembic import op

revision = "276"
down_revision = "275"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("piece_moves", sa.Column("reason", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("piece_moves", "reason")
