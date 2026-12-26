"""Eine Anfrage der Website merkt sich, was gewählt war (Produkte, Stufe 1): daraus entsteht der Entwurf der Offerte.

Revision ID: 292
Revises: 291
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "292"
down_revision = "291"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("wish", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("messages", "wish")
