"""Lohn, Durchlauf 1 «Anstellung und Angaben» (``docs/konzept/lohn-bauplan.md`` §6.1–6.3).

* ``time_contracts`` wird die **Anstellung**: Lohnspalten, alle nullable (bestehende Zeilen
  bleiben, wie sie sind – der Trigger verbietet ``UPDATE``), dazu ``replaces_id`` (Berichtigung,
  eindeutig). Der eindeutige Index «ein Vertrag je Tag» weicht einem gewöhnlichen: eine
  Berichtigung trägt denselben Stichtag; «je Tag höchstens ein gültiger Vertrag» prüft der Dienst
  unter der Sperre der Person.
* ``staff_facts`` – Personalangaben (append-only, Kette über ``replaces_id``).
* ``pay_rates`` – Sätze je eigene Gesellschaft und Stichtag (append-only).

Die append-only-Trigger schreibt der Start (``domain/log.append_only_sql``).

Revision ID: 207
Revises: 206
"""

from alembic import op

revision = "207"
down_revision = "206"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE time_contracts
  ADD COLUMN IF NOT EXISTS monthly_wage numeric(10, 2),
  ADD COLUMN IF NOT EXISTS function varchar(80),
  ADD COLUMN IF NOT EXISTS thirteenth boolean,
  ADD COLUMN IF NOT EXISTS no_overtime_surcharge boolean,
  ADD COLUMN IF NOT EXISTS arg_group varchar(12),
  ADD COLUMN IF NOT EXISTS flat_expenses numeric(8, 2),
  ADD COLUMN IF NOT EXISTS flat_expenses_kind varchar(8),
  ADD COLUMN IF NOT EXISTS probation_months smallint,
  ADD COLUMN IF NOT EXISTS notice_months smallint,
  ADD COLUMN IF NOT EXISTS probation_notice_days smallint,
  ADD COLUMN IF NOT EXISTS service_from date,
  ADD COLUMN IF NOT EXISTS ahv_allowance_waived boolean,
  ADD COLUMN IF NOT EXISTS exit_kind varchar(12),
  ADD COLUMN IF NOT EXISTS exit_reason text,
  ADD COLUMN IF NOT EXISTS replaces_id bigint REFERENCES time_contracts (id) ON DELETE RESTRICT;
DROP INDEX IF EXISTS uq_time_contracts_person_from;
CREATE INDEX IF NOT EXISTS ix_time_contracts_person_from ON time_contracts (person_object_id, valid_from);
CREATE UNIQUE INDEX IF NOT EXISTS uq_time_contracts_replaces ON time_contracts (replaces_id)
  WHERE replaces_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS staff_facts (
  id bigserial PRIMARY KEY,
  person_object_id bigint NOT NULL,
  kind varchar(24) NOT NULL,
  key varchar(24) NOT NULL DEFAULT '',
  valid_from date NOT NULL,
  value jsonb NOT NULL,
  confirmed_by bigint,
  replaces_id bigint REFERENCES staff_facts (id) ON DELETE RESTRICT,
  created_by bigint,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_staff_facts_person ON staff_facts (person_object_id, kind);
CREATE UNIQUE INDEX IF NOT EXISTS uq_staff_facts_replaces ON staff_facts (replaces_id)
  WHERE replaces_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_staff_facts_root ON staff_facts (person_object_id, kind, key)
  WHERE replaces_id IS NULL;

CREATE TABLE IF NOT EXISTS pay_rates (
  id bigserial PRIMARY KEY,
  company_object_id bigint NOT NULL,
  valid_from date NOT NULL,
  rates jsonb NOT NULL,
  created_by bigint,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_pay_rates_company_from ON pay_rates (company_object_id, valid_from);
""")


def downgrade() -> None:
    raise RuntimeError("207 lässt sich nicht zurückdrehen – Lohnangaben sind append-only.")
