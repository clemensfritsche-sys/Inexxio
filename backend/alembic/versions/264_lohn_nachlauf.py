"""Nachlauf zur Schlussabrechnung und berichtigtes AHV-Akonto (Soll ``tests/payroll_cases/d3_soll.md`` §1.10).

* ``uq_wage_slips_root`` gilt nicht mehr für ``late``: nach einem bezahlten Nachlauf kann im selben Monat ein weiterer
  nötig sein (jeder ist nur der Unterschied zu allem davor).
* ``pay_akontos``: eine Berichtigung ist eine neue Zeile derselben Periode – der Index bleibt, ohne «genau eine».

Revision ID: 264
Revises: 263
"""

import sqlalchemy as sa
from alembic import op

revision = "264"
down_revision = "263"
branch_labels = None
depends_on = None

ROOT = ["person_object_id", "company_object_id", "month", "kind"]


def upgrade() -> None:
    op.drop_index("uq_wage_slips_root", table_name="wage_slips")
    op.create_index("uq_wage_slips_root", "wage_slips", ROOT, unique=True,
                    postgresql_where=sa.text("replaces_id IS NULL AND kind <> 'late'"))
    op.drop_index("uq_pay_akontos_period", table_name="pay_akontos")
    op.create_index("ix_pay_akontos_period", "pay_akontos", ["company_object_id", "period"])


def downgrade() -> None:
    op.drop_index("ix_pay_akontos_period", table_name="pay_akontos")
    op.create_index("uq_pay_akontos_period", "pay_akontos", ["company_object_id", "period"], unique=True)
    op.drop_index("uq_wage_slips_root", table_name="wage_slips")
    op.create_index("uq_wage_slips_root", "wage_slips", ROOT, unique=True,
                    postgresql_where=sa.text("replaces_id IS NULL"))
