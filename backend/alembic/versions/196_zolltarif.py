"""Jede Zolltarifnummer in einer Form: «8306.29» (6 Ziffern) bzw. «8306.2900» (8) – auch die
schon gespeicherten, an Artikeln und Belegzeilen (T3 Nr. 30).

Neu Eingetipptes schreibt ``domain/hs.tidy`` so; diese Migration zieht einmal nach. Die Regel
steht hier eingefroren: Leerzeichen und Punkte weg; sind es dann 6 bis 8 Ziffern, Punkt nach der
vierten. Was keine Zolltarifnummer ist, bleibt, wie es ist.

Revision ID: 196
Revises: 195
"""

from alembic import op

revision = "196"
down_revision = "195"
branch_labels = None
depends_on = None

_SQL = """
UPDATE {table} SET hs_code = left(d, 4) || '.' || substr(d, 5)
FROM (SELECT id AS rid, translate(hs_code, ' .', '') AS d FROM {table}
      WHERE hs_code IS NOT NULL) s
WHERE {table}.id = s.rid AND s.d ~ '^[0-9]{{6,8}}$'
  AND {table}.hs_code IS DISTINCT FROM left(s.d, 4) || '.' || substr(s.d, 5)
"""


def upgrade() -> None:
    for table in ("articles", "voucher_lines"):
        op.execute(_SQL.format(table=table))


def downgrade() -> None:
    """Die frühere Schreibweise ist nicht gespeichert – zurück bleibt die eine Form."""
