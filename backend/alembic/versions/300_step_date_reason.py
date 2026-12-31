"""«Ich muss warten» am Schritt (Inhaber 31.12.2026, U136): der Termin trägt, worauf gewartet wird.

* ``step_dates.reason`` – ein Satz; leer = ein gewöhnlicher Termin. Eine neue, leere Spalte; bestehende Zeilen ändern sich
  nicht. Ohne Tag gibt es keinen Grund (entfernt ist entfernt).

Revision ID: 300
Revises: 299
"""

from alembic import op

revision = "300"
down_revision = "299"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE step_dates ADD COLUMN IF NOT EXISTS reason text;
ALTER TABLE step_dates DROP CONSTRAINT IF EXISTS ck_step_dates_reason;
ALTER TABLE step_dates ADD CONSTRAINT ck_step_dates_reason CHECK (reason IS NULL OR day IS NOT NULL);
""")


def downgrade() -> None:
    op.execute("""
ALTER TABLE step_dates DROP CONSTRAINT IF EXISTS ck_step_dates_reason;
ALTER TABLE step_dates DROP COLUMN IF EXISTS reason;
""")
