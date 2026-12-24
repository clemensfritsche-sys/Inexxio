"""«Nicht mahnen bis» an einer Rechnung – ein Tag mit Grund (Zahlungsvereinbarung, Reklamation, Konkurs).

Append-only: die jüngste Zeile gilt; eine ohne Tag hebt die davor auf.

Revision ID: 265
Revises: 264
"""

import sqlalchemy as sa
from alembic import op

revision = "265"
down_revision = "264"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "reminder_pauses",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("money_event_id", sa.BigInteger(), sa.ForeignKey("money_events.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("until", sa.Date(), nullable=True),
        sa.Column("reason", sa.String(200), nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("until IS NULL OR length(btrim(coalesce(reason, ''))) > 0", name="reminder_pauses_reason_check"),
    )
    op.create_index("ix_reminder_pauses_money_event_id", "reminder_pauses", ["money_event_id"])


def downgrade() -> None:
    op.drop_table("reminder_pauses")
