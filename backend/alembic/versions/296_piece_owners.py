"""Wem ein Stück gehört, mit Tag (Produkte, U114): das Inventar per 31.12. liest den Besitzer von damals.

* ``piece_owners`` – append-only: ab ``day`` und weiter gehört das Stück diesem (leer = uns). Was heute an
  ``pieces.owner_object_id`` steht, gilt ab dem Eingang – genau so rechnete das Inventar bisher.
* ``pieces.owner_object_id`` liest niemand mehr; die Spalte geht im Folge-Deploy (Zwei-Deploy-Regel).

Revision ID: 296
Revises: 295
"""

import sqlalchemy as sa
from alembic import op

revision = "296"
down_revision = "295"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "piece_owners",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("piece_id", sa.BigInteger(), sa.ForeignKey("pieces.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("owner_object_id", sa.BigInteger(), nullable=True),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_piece_owners_piece", "piece_owners", ["piece_id", "id"])
    op.execute("INSERT INTO piece_owners (piece_id, owner_object_id, day) "
               "SELECT id, owner_object_id, (created_at AT TIME ZONE 'Europe/Zurich')::date FROM pieces "
               "WHERE owner_object_id IS NOT NULL ORDER BY id")
    op.drop_index("ix_pieces_owner", table_name="pieces")


def downgrade() -> None:
    op.create_index("ix_pieces_owner", "pieces", ["owner_object_id"], postgresql_where=sa.text("owner_object_id IS NOT NULL"))
    op.drop_table("piece_owners")
