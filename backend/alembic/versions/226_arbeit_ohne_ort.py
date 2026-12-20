"""R1 Korrekturen – eine Arbeit braucht ihren Ort erst mit Bezug zum Ausland (Inhaber 20.12.2026).

``ck_voucher_lines_work_place`` (Migration 225: ``(kind = 'work') = (work_place IS NOT NULL)``) wird gelockert zu
``kind = 'work' OR work_place IS NULL``: ein Ort nur bei ``work``, aber eine Arbeit im Inland ohne Ort. Mit Bezug
zum Ausland ersetzt der Halt «Wo und woran?» die alte Pflicht (``domain/vat_place.where_problem``) – kein Papier geht,
solange die Antwort fehlt. Keine Datenänderung: jede bestehende Zeile erfüllt die neue Regel.

Revision ID: 226
Revises: 225
"""

from alembic import op

revision = "226"
down_revision = "225"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE voucher_lines DROP CONSTRAINT IF EXISTS ck_voucher_lines_work_place;
ALTER TABLE voucher_lines
  ADD CONSTRAINT ck_voucher_lines_work_place CHECK (kind = 'work' OR work_place IS NULL);
""")


def downgrade() -> None:
    raise RuntimeError("226 wird nicht zurückgenommen – eine neue Migration korrigiert.")
