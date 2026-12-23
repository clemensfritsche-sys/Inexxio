"""«Höhere leitende Tätigkeit – Überstunden mit dem Lohn abgegolten» am Vertrag (Änderungsakte U64): solange er
gilt, läuft kein Stundenkonto (``time_ledger.ledger``). Leer heisst nein – jeder bestehende Vertrag bleibt, wie er ist.

Revision ID: 263
Revises: 262
"""

import sqlalchemy as sa
from alembic import op

revision = "263"
down_revision = "262"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("time_contracts", sa.Column("overtime_included", sa.Boolean(), nullable=True))


def downgrade() -> None:
    op.drop_column("time_contracts", "overtime_included")
