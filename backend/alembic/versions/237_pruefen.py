"""E11 «Prüfen» (Bauplan E11; R29–R38, T3, T4, T8, T9).

* ``check_answers`` – die Antworten auf Prüfpunkte, je «erledigt» (``step_facts``) und Prüfpunkt genau eine (R30);
  berichtigt mit einer neuen Zeile mit Grund, die auf die alte zeigt. Am Foto geprüft ist vermerkt (R35), das
  Prüfmittel freiwillig. append-only.
* ``order_deviations`` – die Abweichungen im Auftrag («vor der Prüfung gemacht», ein Prüfpunkt weg, «nicht nötig»
  mit Prüfpunkten, «anders gemacht», eine neue Fassung übernommen oder behalten) und ihre Entscheide (bestätigt,
  verrechnet bzw. Kulanz als Position). append-only.

Die Prüfpunkte selbst stehen im Inhalt der Fassung (``versions.content``) – keine Spalte.

Revision ID: 237
Revises: 236
"""

from alembic import op

revision = "237"
down_revision = "236"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE TABLE IF NOT EXISTS check_answers (
  id bigserial PRIMARY KEY,
  order_id bigint NOT NULL REFERENCES orders (id) ON DELETE RESTRICT,
  fact_id bigint NOT NULL REFERENCES step_facts (id) ON DELETE RESTRICT,
  point integer NOT NULL,
  "values" jsonb NOT NULL DEFAULT '[]'::jsonb,
  good boolean,
  document_id bigint REFERENCES documents (id) ON DELETE RESTRICT,
  image varchar(200),
  remote boolean NOT NULL DEFAULT false,
  tool_piece_id bigint REFERENCES pieces (id) ON DELETE RESTRICT,
  corrects_id bigint REFERENCES check_answers (id) ON DELETE RESTRICT,
  reason text,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_check_answers_point CHECK (point >= 0),
  CONSTRAINT ck_check_answers_reason CHECK (corrects_id IS NULL OR length(btrim(coalesce(reason, ''))) > 0)
);
CREATE INDEX IF NOT EXISTS ix_check_answers_order ON check_answers (order_id, id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_check_answers_once ON check_answers (fact_id, point) WHERE corrects_id IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_check_answers_corrects ON check_answers (corrects_id)
  WHERE corrects_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS order_deviations (
  id bigserial PRIMARY KEY,
  order_id bigint NOT NULL REFERENCES orders (id) ON DELETE RESTRICT,
  kind varchar(10) NOT NULL,
  step integer,
  point integer,
  piece_id bigint REFERENCES pieces (id) ON DELETE RESTRICT,
  fact_id bigint REFERENCES step_facts (id) ON DELETE RESTRICT,
  version_id bigint REFERENCES versions (id) ON DELETE RESTRICT,
  money boolean NOT NULL DEFAULT false,
  reason text,
  refers_id bigint REFERENCES order_deviations (id) ON DELETE RESTRICT,
  voucher_line_id bigint REFERENCES voucher_lines (id) ON DELETE RESTRICT,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_order_deviations_kind
    CHECK (kind IN ('early', 'drop', 'skip', 'other', 'adopt', 'keep', 'confirm', 'bill')),
  CONSTRAINT ck_order_deviations_refers CHECK ((kind IN ('confirm', 'bill')) = (refers_id IS NOT NULL)),
  CONSTRAINT ck_order_deviations_reason
    CHECK (kind NOT IN ('drop', 'other', 'keep') OR length(btrim(coalesce(reason, ''))) > 0),
  CONSTRAINT ck_order_deviations_bill CHECK ((kind = 'bill') = (voucher_line_id IS NOT NULL)),
  CONSTRAINT ck_order_deviations_version CHECK ((kind IN ('adopt', 'keep')) = (version_id IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS ix_order_deviations_order ON order_deviations (order_id, id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_order_deviations_decided ON order_deviations (refers_id, kind)
  WHERE refers_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_order_deviations_version ON order_deviations (order_id, version_id)
  WHERE version_id IS NOT NULL;
""")


def downgrade() -> None:
    raise RuntimeError("237 wird nicht zurückgenommen – eine neue Migration korrigiert.")
