"""«Überall abmelden» an der Person: Anmeldungen vor diesem Zeitpunkt gelten nicht mehr (``core/auth``).

Revision ID: 267
Revises: 265
"""

import sqlalchemy as sa
from alembic import op

revision = "267"
down_revision = "265"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("user_profiles", sa.Column("sessions_since", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("user_profiles", "sessions_since")
