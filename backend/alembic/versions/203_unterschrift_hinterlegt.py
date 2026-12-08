"""**Die hinterlegte Unterschrift** (``user_profiles.signature``): ein kleines PNG, das die Person
einmal zeichnet oder fotografiert und danach mit einem Klick verwendet. Ändern kann sie nur sie
selbst (``/api/v1/auth/me/signature``); an einem Papier liegt immer eine Kopie.

Revision ID: 203
Revises: 202
"""

import sqlalchemy as sa
from alembic import op

revision = "203"
down_revision = "202"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("user_profiles", sa.Column("signature", sa.LargeBinary(), nullable=True))


def downgrade() -> None:
    op.drop_column("user_profiles", "signature")
