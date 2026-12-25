"""Ein Stück darf eine freie Bezeichnung tragen («Halle 2, 5 t») – neu und leer, nichts wird nachgefüllt.

Änderbar ist sie trotz append-only: der Trigger (``domain/log.CHANGEABLE``) wird beim Start geschrieben.

Revision ID: 275
Revises: 274
"""

import sqlalchemy as sa
from alembic import op

revision = "275"
down_revision = "274"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("pieces", sa.Column("designation", sa.String(120), nullable=True))


def downgrade() -> None:
    op.drop_column("pieces", "designation")
