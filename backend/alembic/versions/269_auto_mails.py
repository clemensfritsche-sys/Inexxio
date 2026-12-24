"""Automatische Mails je Zieladresse zählen (Anmeldelink, Bestätigung des Formulars) – nur eine Prüfsumme der Adresse.

Revision ID: 269
Revises: 268
"""

import sqlalchemy as sa
from alembic import op

revision = "269"
down_revision = "268"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "auto_mails",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("recipient", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_auto_mails_recipient", "auto_mails", ["recipient", "kind", "created_at"])
    op.create_index("ix_auto_mails_created_at", "auto_mails", ["created_at"])


def downgrade() -> None:
    op.drop_table("auto_mails")
