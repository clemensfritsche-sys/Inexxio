"""Lohn 2b (Prüfung): eine Quittung wird genau einmal bestätigt.

* ``uq_pay_lines_expense_document`` – je Dokument höchstens eine Zeile ``expenses`` mit Dokument
  (die Bestätigung, ``services/payroll_time.confirm_expense``); eine Rücknahme trägt kein Dokument.

Revision ID: 211
Revises: 210
"""

from alembic import op

revision = "211"
down_revision = "210"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_pay_lines_expense_document ON pay_lines "
               "(document_id) WHERE art = 'expenses' AND document_id IS NOT NULL")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_pay_lines_expense_document")
