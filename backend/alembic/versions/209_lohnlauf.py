"""Lohn 2a «Lohnlauf Kern»: Abrechnungen, Zeilen von Hand, Quellensteuer je Kanton.

* ``wage_slips`` – je Person, Gesellschaft und Monat die freigegebene Abrechnung (eingefroren,
  ``slip`` geheim im Log); ein Neu-Freigeben ersetzt sie (``replaces_id``, eindeutig).
* ``pay_lines`` – Zeilen von Hand je Person und Monat; eine falsche nimmt eine neue zurück
  (``voids_id``, eindeutig).
* ``pay_rates.rates``: die Quellensteuer steht **je Kanton** (``qst``, Liste) statt einmal je
  Gesellschaft (Befund B1); die Bezugsprovision kommt aus der Tarifdatei. Bestehende Sätze verlieren
  die beiden alten Felder (für welchen Kanton sie galten, sagten sie nicht) und bekommen eine
  leere Liste – dazu ruht ihr append-only-Trigger für diese eine Anweisung.

Die append-only-Trigger schreibt der Start (``domain/log.append_only_sql``).

Revision ID: 209
Revises: 208
"""

from alembic import op

revision = "209"
down_revision = "208"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE TABLE IF NOT EXISTS wage_slips (
  id bigserial PRIMARY KEY,
  person_object_id bigint NOT NULL,
  company_object_id bigint NOT NULL,
  month date NOT NULL,
  kind varchar(12) NOT NULL,
  slip jsonb NOT NULL,
  checksum varchar(64) NOT NULL,
  document_id bigint REFERENCES documents (id) ON DELETE RESTRICT,
  replaces_id bigint REFERENCES wage_slips (id) ON DELETE RESTRICT,
  created_by bigint,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_wage_slips_company_month ON wage_slips (company_object_id, month);
CREATE INDEX IF NOT EXISTS ix_wage_slips_person ON wage_slips (person_object_id, month);
CREATE UNIQUE INDEX IF NOT EXISTS uq_wage_slips_replaces ON wage_slips (replaces_id)
  WHERE replaces_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_wage_slips_root
  ON wage_slips (person_object_id, company_object_id, month, kind) WHERE replaces_id IS NULL;

CREATE TABLE IF NOT EXISTS pay_lines (
  id bigserial PRIMARY KEY,
  person_object_id bigint NOT NULL,
  month date NOT NULL,
  art varchar(24) NOT NULL,
  amount numeric(12, 2) NOT NULL,
  reason text NOT NULL,
  document_id bigint REFERENCES documents (id) ON DELETE RESTRICT,
  voids_id bigint REFERENCES pay_lines (id) ON DELETE RESTRICT,
  created_by bigint,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_pay_lines_person_month ON pay_lines (person_object_id, month);
CREATE UNIQUE INDEX IF NOT EXISTS uq_pay_lines_voids ON pay_lines (voids_id)
  WHERE voids_id IS NOT NULL;

DO $m$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'trg_pay_rates_append_only') THEN
    ALTER TABLE pay_rates DISABLE TRIGGER trg_pay_rates_append_only;
  END IF;
  UPDATE pay_rates SET rates = (rates - 'qst_debtor_number' - 'qst_commission_pct')
                               || '{"qst": []}'::jsonb
   WHERE NOT rates ? 'qst';
  IF EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'trg_pay_rates_append_only') THEN
    ALTER TABLE pay_rates ENABLE TRIGGER trg_pay_rates_append_only;
  END IF;
END $m$;
""")


def downgrade() -> None:
    raise RuntimeError("209 lässt sich nicht zurückdrehen – Abrechnungen sind append-only.")
