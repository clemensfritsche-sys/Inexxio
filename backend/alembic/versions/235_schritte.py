"""E10a «Schritte, Aufgaben, Zeit» (Bauplan E10; R10, R28, R29, R36 ohne Prüfpunkte, R44, R49–R51, R57).

* ``step_facts`` – was an einem Schritt eines Auftrags geschah, je Zeile eine Tatsache (append-only):
  ``done`` (erledigt – je Stück, ohne Stück am Auftrag), ``skipped`` («nicht nötig» an einem «manchmal»-Schritt,
  mit Grund, für alle Stücke) und ``undone`` (zurückgenommen – zeigt auf die Tatsache, die es aufhebt). Ohne Scan
  nachgetragen trägt einen Grund (R57).
* ``task_takes`` – jedes «Nehmen» einer Aufgabe mit Zeitpunkt (append-only; ``task_key`` leer = losgelassen). Die
  Stunden je Aufgabe sind abgeleitet: gestempelte Blöcke ab diesem Zeitpunkt bis zum nächsten (R50) – der Stempel
  und der Lohn bleiben unberührt.
* ``pieces.origin`` kennt ``made`` (im Auftrag entstanden, Start «Neue Stücke»).

Revision ID: 235
Revises: 234
"""

from alembic import op

revision = "235"
down_revision = "234"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE TABLE IF NOT EXISTS step_facts (
  id bigserial PRIMARY KEY,
  order_id bigint NOT NULL REFERENCES orders (id) ON DELETE RESTRICT,
  step integer NOT NULL,
  piece_id bigint REFERENCES pieces (id) ON DELETE RESTRICT,
  kind varchar(10) NOT NULL,
  undoes_id bigint REFERENCES step_facts (id) ON DELETE RESTRICT,
  scanned boolean NOT NULL DEFAULT false,
  reason text,
  created_by bigint,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_step_facts_step CHECK (step >= 1),
  CONSTRAINT ck_step_facts_kind CHECK (kind IN ('done', 'skipped', 'undone')),
  CONSTRAINT ck_step_facts_undoes CHECK ((kind = 'undone') = (undoes_id IS NOT NULL)),
  CONSTRAINT ck_step_facts_skip_reason CHECK (kind <> 'skipped' OR length(btrim(coalesce(reason, ''))) > 0)
);
CREATE INDEX IF NOT EXISTS ix_step_facts_order ON step_facts (order_id, id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_step_facts_undoes ON step_facts (undoes_id) WHERE undoes_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS task_takes (
  id bigserial PRIMARY KEY,
  person_object_id bigint NOT NULL,
  task_key varchar(120),
  object_id bigint,
  at timestamp with time zone NOT NULL DEFAULT now(),
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_task_takes_person ON task_takes (person_object_id, at);
CREATE INDEX IF NOT EXISTS ix_task_takes_object ON task_takes (object_id);

ALTER TABLE pieces DROP CONSTRAINT IF EXISTS ck_pieces_origin;
ALTER TABLE pieces ADD CONSTRAINT ck_pieces_origin CHECK (origin IN ('supplier', 'customer', 'found', 'made'));
""")


def downgrade() -> None:
    raise RuntimeError("235 wird nicht zurückgenommen – eine neue Migration korrigiert.")
