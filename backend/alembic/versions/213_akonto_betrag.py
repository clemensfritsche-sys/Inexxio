"""Lohn 3 «Jahresende»: der Betrag des AHV-Akontos (Soll d3 B4, Entscheid 3 vom 15.12.2026).

* ``pay_akontos`` – je Gesellschaft und Periode der bezahlte Betrag der Akontorechnung (append-only,
  ``amount`` geheim im Log). Das Ereignis ``pay.akonto`` nennt nur Periode und Zeile; ein Ereignis von
  früher ohne Zeile zählt im Abgleich der AHV-Lohnbescheinigung 0 und wird dort genannt.

Den append-only-Trigger schreibt der Start (``domain/log.append_only_sql``).

Revision ID: 213
Revises: 211 (beim Zusammenführen mit Paket A «Austritt»: 212)
"""

from alembic import op

revision = "213"
down_revision = "211"   # Paket A nimmt 212 – beim Zusammenführen hierher "212"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE TABLE IF NOT EXISTS pay_akontos (
  id bigserial PRIMARY KEY,
  company_object_id bigint NOT NULL,
  period varchar(7) NOT NULL,
  amount numeric(12, 2) NOT NULL,
  created_by bigint,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_pay_akontos_period ON pay_akontos (company_object_id, period);
""")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS pay_akontos")
